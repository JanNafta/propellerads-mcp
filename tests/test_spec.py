"""Every tool must call a method and route that exist in the PropellerAds v5 spec.

No network: requests are answered by a local fake transport. The routes come from the
public spec (see propellerads_v5_routes.json for the source and the date it was read).
"""

import asyncio
import json
import pathlib
import re

import httpx
import pytest

from propellerads_mcp import client as client_module
from propellerads_mcp import server
from propellerads_mcp.client import PropellerAdsClient, PropellerAdsError

ROUTES = json.loads(
    (pathlib.Path(__file__).parent / "propellerads_v5_routes.json").read_text()
)["routes"]

ROW = {
    "campaign_id": 7, "zone_id": 501, "banner_id": 9, "impressions": "1000",
    "clicks": 100, "conversions": 0, "spent": "25.50", "payout": "0",
}
CAMPAIGN = {"id": 7, "name": "Example", "status": 6, "rate_model": "cpc",
            "limit_daily_amount": 50, "creatives": [{"id": 9}]}


def find_route(method, path):
    # Exact paths win over templates, as in any OpenAPI router
    for key in sorted(ROUTES, key=lambda k: k.count("{")):
        m, template = key.split(" ", 1)
        if m == method and re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", template), path):
            return key
    return None


class FakeApi:
    """Answers like the API and checks each request against the spec."""

    def __init__(self, rows=None, pages=1):
        self.calls, self.rows, self.pages = [], rows if rows is not None else [ROW], pages

    def __call__(self, request):
        path = request.url.path.removeprefix("/v5")
        route = find_route(request.method, path)
        assert route, f"{request.method} {path} is not in the v5 spec"
        spec = ROUTES[route]
        query = request.url.params
        body = json.loads(request.content) if request.content else None
        assert set(query.keys()) <= set(spec["query"]), (route, set(query.keys()))
        assert set(spec["query_required"]) <= set(query.keys()), route
        if isinstance(body, dict):
            assert set(body) <= set(spec["body"]), (route, set(body) - set(spec["body"]))
            assert set(spec["body_required"]) <= set(body), route
            kinds = {"array": list, "object": dict, "string": str, "boolean": bool}
            for key, value in body.items():
                kind = kinds.get(spec["body"][key])
                assert kind is None or isinstance(value, kind), (route, key, value)
        self.calls.append((route, query, body))
        return httpx.Response(200, json=self.answer(route, query))

    def answer(self, route, query):
        if route.endswith("/adv/statistics"):
            return [{"items": self.rows, "totals": {}}]
        if route == "GET /adv/campaigns":
            page = int(query.get("page", 1))
            return {"result": [{**CAMPAIGN, "id": 6 + page, "name": f"Example {page}"}],
                    "meta": {"total_pages": self.pages, "page": page}}
        if route in ("GET /adv/campaigns/{campaignId}", "POST /adv/campaigns/{campaignId}/clone"):
            return CAMPAIGN
        if route == "GET /adv/balance":
            return "123.45"
        if "zone_rates" in route or route.endswith("/rates/"):
            return {"result": [{"id": 1, "amount": 0.1, "countries": ["us"], "zone_id": 501}]}
        return {"result": []} if route.startswith("GET") else {"message": "ok"}


def run(tool, args=None, api=None):
    api = api or FakeApi()
    client = PropellerAdsClient(api_token="test-token")
    client.client.close()
    client.client = httpx.Client(
        base_url=client.BASE_URL, transport=httpx.MockTransport(api),
    )
    return asyncio.run(server.handle_tool(client, tool, dict(args or {}))), api


NEW_CAMPAIGN = {
    "name": "Example", "format": "classic_push", "rate_model": "cpc", "countries": ["US", "GB"],
    "bid": 0.05, "daily_amount": 50, "target_url": "https://example.com/", "started_at": "2027-01-04",
}
DATES = {"date_from": "2026-12-01", "date_to": "2026-12-07"}

# The 21 tools of version 1.0, then the ones added in 1.1. Value: arguments and expected routes.
STATS = "GET /adv/statistics"
ONE = "GET /adv/campaigns/{campaignId}"
CASES = {
    "list_campaigns": ({"status": "active", "ad_format": "push"}, ["GET /adv/campaigns"]),
    "get_campaign_details": ({"campaign_id": 7}, [ONE]),
    "create_campaign": (NEW_CAMPAIGN, ["POST /adv/campaigns"]),
    "update_campaign": ({"campaign_id": 7, "limit_daily_amount": 60}, ["PATCH /adv/campaigns/{campaignId}"]),
    "start_campaigns": ({"campaign_ids": [7]}, ["PUT /adv/campaigns/play"]),
    "stop_campaigns": ({"campaign_ids": [7]}, ["PUT /adv/campaigns/stop"]),
    "clone_campaign": ({"campaign_id": 7, "new_name": "Copy"},
                       ["POST /adv/campaigns/{campaignId}/clone", "PATCH /adv/campaigns/{campaignId}"]),
    "get_performance_report": ({**DATES, "group_by": ["date", "country"]}, [STATS]),
    "get_campaign_performance": ({"campaign_id": 7, **DATES}, [STATS, ONE]),
    "compare_periods": ({"period1_from": "2026-12-01", "period1_to": "2026-12-07",
                         "period2_from": "2026-12-08", "period2_to": "2026-12-14"}, [STATS, STATS]),
    "get_zone_performance": ({"campaign_id": 7, **DATES}, [STATS]),
    "get_creative_performance": ({"campaign_id": 7, **DATES}, [STATS]),
    "find_underperforming_zones": ({"campaign_id": 7, **DATES}, [STATS]),
    "find_top_zones": ({"campaign_id": 7, **DATES}, [STATS]),
    "find_scaling_opportunities": (DATES, ["GET /adv/campaigns", STATS]),
    "add_to_blacklist": ({"campaign_id": 7, "zone_ids": [501]},
                         ["PATCH /adv/campaigns/{campaignId}/targeting/exclude/zone"]),
    "add_to_whitelist": ({"campaign_id": 7, "zone_ids": [501]},
                         ["PATCH /adv/campaigns/{campaignId}/targeting/include/zone"]),
    "auto_blacklist_zones": ({"campaign_id": 7, "dry_run": False, **DATES},
                             [STATS, "PATCH /adv/campaigns/{campaignId}/targeting/exclude/zone"]),
    "get_balance": ({}, ["GET /adv/balance"]),
    "get_available_countries": ({}, ["GET /collections/countries"]),
    "get_ad_formats": ({}, []),  # answered locally, the API has no such route
    # Added in 1.1
    "start_creatives": ({"creative_ids": [9]}, ["PUT /adv/creatives/start"]),
    "stop_creatives": ({"creative_ids": [9]}, ["PUT /adv/creatives/stop"]),
    "get_campaign_rates": ({"campaign_id": 7}, ["GET /adv/campaigns/{campaignId}/rates/"]),
    "set_campaign_rate": ({"campaign_id": 7, "amount": 0.1, "countries": ["US"]},
                          ["PUT /adv/campaigns/{campaignId}/rates/"]),
    "update_campaign_url": ({"campaign_id": 7, "url": "https://example.com/"},
                            ["PUT /adv/campaigns/{campaignId}/url/"]),
    "get_zone_rates": ({"campaign_id": 7}, ["GET /adv/campaigns/{campaignId}/zone_rates"]),
    "set_zone_rate": ({"campaign_id": 7, "zone_id": 501, "amount": 0.1},
                      ["PUT /adv/campaigns/{campaignId}/zone_rates/{zoneId}"]),
    "delete_zone_rate": ({"campaign_id": 7, "zone_id": 501},
                         ["DELETE /adv/campaigns/{campaignId}/zone_rates/{zoneId}"]),
    "get_zone_groups": ({}, ["GET /adv/zone-groups/"]),
    "query_statistics": ({"day_from": "2026-12-01", "day_to": "2026-12-07", "group_by": ["zone"],
                          "campaign_id": 7, "min_spend": 10, "max_conversions": 0,
                          "order_by": "spent"}, ["POST /adv/statistics"]),
    "get_targeting_options": ({"type": "os"}, ["GET /collections/targeting/os"]),
    "list_collection_types": ({}, ["GET /collections"]),
    "list_creatives": ({"campaign_id": 7}, [ONE]),
    "create_creative": ({"campaign_id": 7, "title": "A", "description": "B", "icon": "data:,"},
                        ["POST /adv/campaigns/{campaignId}/creatives"]),
    "update_creative": ({"creative_id": 9, "updates": {
        "title": "A", "description": "B", "icon": "data:,", "image": "data:,"}},
        ["PATCH /adv/creatives/{creativeId}"]),
    "get_campaign_targeting": ({"campaign_id": 7, "mode": "exclude"},
                               ["GET /adv/campaigns/{campaignId}/targeting/{type}/"]),
    "set_campaign_targeting": ({"campaign_id": 7, "mode": "include", "targeting": {"os": ["ios"]}},
                               ["PUT /adv/campaigns/{campaignId}/targeting/{type}/"]),
    "set_sub_zone_targeting": ({"campaign_id": 7, "kind": "exclude", "sub_zone_ids": [0]},
                               ["PATCH /adv/campaigns/{campaignId}/targeting/exclude/sub_zone"]),
    "set_sub_zone_other": ({"campaign_id": 7, "zone_ids": [501]},
                           ["PUT /adv/campaigns/{campaignId}/targeting/sub_zone_other"]),
    "get_zone_group": ({"group_id": 3}, ["GET /adv/zone-groups/{id}"]),
    "get_campaigns_rates": ({"campaign_ids": [7, 8]}, ["GET /adv/campaigns/rates/"]),
}


def test_every_tool_has_a_case():
    assert {t.name for t in server.TOOLS} == set(CASES)


@pytest.mark.parametrize("tool", CASES)
def test_method_and_route_match_the_spec(tool):
    args, expected = CASES[tool]
    schema = next(t for t in server.TOOLS if t.name == tool).inputSchema
    assert set(args) <= set(schema["properties"])
    assert set(schema.get("required", [])) <= set(args)
    text, api = run(tool, args)
    assert [c[0] for c in api.calls] == expected
    assert "Unknown tool" not in text


def test_list_campaigns_reads_every_page_and_filters_by_name():
    text, api = run("list_campaigns", {"name": "example 2"}, FakeApi(pages=3))
    assert len(api.calls) == 3
    assert "Example 2" in text and "Example 1" not in text


def test_list_campaigns_sends_numeric_status_and_api_format():
    _, api = run("list_campaigns", {"status": "paused", "ad_format": "in-page-push"})
    query = api.calls[0][1]
    assert query["status[]"] == "7" and query["formats[]"] == "ipp"


def test_unknown_filter_is_an_error_not_an_unfiltered_list():
    with pytest.raises(PropellerAdsError):
        run("list_campaigns", {"status": "actve"})


def test_spend_is_read_from_the_spent_field():
    text, _ = run("find_underperforming_zones", {"campaign_id": 7, "min_spend": 25})
    assert "501" in text and "$25.50" in text


def test_auto_blacklist_is_a_preview_by_default():
    text, api = run("auto_blacklist_zones", {"campaign_id": 7})
    assert [c[0] for c in api.calls] == [STATS] and "Dry Run" in text


def test_zones_past_the_first_100_are_not_lost():
    rows = [{**ROW, "zone_id": i, "spent": 1} for i in range(150)] + [{**ROW, "zone_id": 999, "spent": 80}]
    text, api = run("auto_blacklist_zones", {"campaign_id": 7, "dry_run": False}, FakeApi(rows))
    assert api.calls[-1][2] == {"zone": ["999"]}
    text, _ = run("get_zone_performance", {"campaign_id": 7, "limit": 1}, FakeApi(rows))
    assert "| 999 |" in text and "| 0 |" not in text.splitlines()[-1][:6]


def test_compare_periods_adds_up_every_campaign():
    rows = [{**ROW, "campaign_id": i, "impressions": 1000} for i in range(3)]
    text, _ = run("compare_periods", CASES["compare_periods"][0], FakeApi(rows))
    assert "| Impressions | 3,000 | 3,000 |" in text and "$76.50" in text


def test_create_campaign_body():
    _, api = run("create_campaign", NEW_CAMPAIGN)
    body = api.calls[0][2]
    assert body["status"] == 1  # draft
    assert body["direction"] == "nativeads"
    assert body["started_at"] == "04/01/2027"
    assert body["rates"] == [{"amount": 0.05, "countries": ["us", "gb"]}]
    assert body["targeting"]["zone_type"] == {"list": [42], "is_excluded": True}
    assert len(body["targeting"]["time_table"]["list"]) == 168


def test_create_campaign_dry_run_sends_nothing():
    text, api = run("create_campaign", {**NEW_CAMPAIGN, "dry_run": True})
    assert api.calls == [] and "DRY RUN" in text


def test_create_campaign_without_countries_sends_nothing():
    api = FakeApi()
    args = {k: v for k, v in NEW_CAMPAIGN.items() if k != "countries"}
    with pytest.raises(PropellerAdsError):
        run("create_campaign", args, api)
    assert api.calls == []


@pytest.mark.parametrize("args", [{"status": "paused"}, {"bid": 1}, {"capping": 24}, {}])
def test_update_campaign_refuses_what_the_api_would_not_apply(args):
    _, api = run("update_campaign", {"campaign_id": 7, **args})
    assert api.calls == []


def test_clone_that_cannot_be_renamed_still_reports_the_copy():
    api = FakeApi()

    def flaky(request):
        if request.method == "PATCH":
            return httpx.Response(400, json={"message": "no"})
        return api(request)

    text, _ = run("clone_campaign", {"campaign_id": 7, "new_name": "Copy"}, flaky)
    assert "was not renamed" in text and '"id": 7' in text


def test_token_only_travels_in_the_header_to_the_official_host():
    client = PropellerAdsClient(api_token="secret-token")
    assert client.client.base_url.host == "ssp-api.propellerads.com"
    assert client.client.headers["Authorization"] == "Bearer secret-token"
    assert client.client.follow_redirects is False
    source = pathlib.Path(client_module.__file__).read_text() + pathlib.Path(server.__file__).read_text()
    hosts = set(re.findall(r"https?://([^/\"\s]+)", source))
    assert hosts == {"ssp-api.propellerads.com"}
