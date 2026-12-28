<div align="center">

# PropellerAds MCP Server

**Run, read and optimize PropellerAds campaigns from your AI assistant**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-1.x-00B4D8?style=for-the-badge)](https://modelcontextprotocol.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![GitHub Stars](https://img.shields.io/github/stars/JanNafta/propellerads-mcp?style=for-the-badge&logo=github)](https://github.com/JanNafta/propellerads-mcp/stargazers)

Connect **Claude** (or any MCP client) to the **PropellerAds** advertiser API and manage your campaigns in plain English.

[Quick Start](#quick-start) · [Available Tools](#available-tools) · [Usage Examples](#usage-examples) · [MCP Configuration](#mcp-configuration)

</div>

> **Version 1.1.** Every call now uses a method, route and parameters from the public [v5 specification](https://ssp-api.propellerads.com/v5/docs/adv/specs.yaml) as read on December 28, 2026, and the tests check it without touching the network. I have not run this version against a live account yet, so try it with read tools and one small draft campaign first. PropellerAds also has an official connector: https://propellerads.com/mcp-connector/

---

## What is this?

PropellerAds MCP is a **Model Context Protocol server** that connects AI assistants to the API v5 of [PropellerAds](https://propellerads.com), a performance advertising platform with multiple traffic sources. The server covers the formats the API lists: onclick, push, in-page push, survey and Telegram ads. Instead of logging into the dashboard, exporting reports and clicking through zone lists, you ask your assistant and it calls the API for you.

Pull performance reports, compare two periods, find zones that spend without converting, blacklist them, clone a profitable campaign into new countries. All from one conversation.

**Built for:**
- Media buyers and performance marketers running push, pop and in-page push traffic
- Advertisers and affiliates promoting apps, ecommerce, lead generation and other offers
- Agencies and in-house UA teams who want reports and zone cleanup without the manual exports
- Anyone running PropellerAds campaigns who wants to work faster

---

## Features

- **Full campaign lifecycle**: create, update, start, stop and clone campaigns without leaving the chat
- **Performance analytics**: impressions, clicks, conversions, spend, CTR, CVR, CPC, CPA and ROI on every report
- **Period comparison**: two date ranges side by side, with the percentage change for each metric
- **Zone-level optimization**: zones that spend without converting, and top zones worth whitelisting
- **Automated blacklisting**: one call finds and blacklists bad zones, in preview mode by default
- **Scaling candidates**: campaigns above your ROI and conversion thresholds (defaults: 50% ROI, 10 conversions)
- **Creative breakdown**: which creatives drive results and which need replacing
- **Token stays out of the chat**: the API token is read from an environment variable

> **About ROI and CPA.** These numbers are only as good as the conversions and payouts you send back to PropellerAds. Without postback tracking, conversions and revenue stay at zero and ROI reads -100%. Set up the postback (or your tracker's integration) before you let the assistant blacklist or scale anything.

---

## Available Tools

42 tools. The 21 below were there in version 1.0. The ones added in 1.1 come after them.

### Campaign Management

| Tool | Description | Required Parameters |
|------|-------------|-------------------|
| `list_campaigns` | List all campaigns with optional filters | None |
| `get_campaign_details` | Get complete campaign info (targeting, creatives, settings) | `campaign_id` |
| `create_campaign` | Create a campaign, as a draft by default. `dry_run: true` shows the payload and sends nothing | `name`, `rate_model`, `target_url`, `started_at`, plus `format`, `countries` and `bid` |
| `update_campaign` | Change name, daily or total budget cap, frequency or capping | `campaign_id` |
| `start_campaigns` | Activate one or more paused campaigns | `campaign_ids` |
| `stop_campaigns` | Pause one or more active campaigns | `campaign_ids` |
| `clone_campaign` | Duplicate an existing campaign. The copy is a draft | `campaign_id` |

**Filters for `list_campaigns`:** `status` (draft, pending, rejected, ready, active, paused, stopped, completed), `ad_format` (push, in-page-push, onclick, survey, telegram), `name` (partial match)

### Statistics and Analytics

| Tool | Description | Required Parameters |
|------|-------------|-------------------|
| `get_performance_report` | Detailed stats with computed metrics (CTR, CVR, CPC, CPA, ROI) | None |
| `get_campaign_performance` | Performance summary for a specific campaign | `campaign_id` |
| `compare_periods` | Compare two time periods with the change for each metric | `period1_from`, `period1_to`, `period2_from`, `period2_to` |
| `get_zone_performance` | Zone (placement) level analytics, sortable | None |
| `get_creative_performance` | Creative level performance breakdown | None |

**Common optional params:** `date_from`, `date_to` (YYYY-MM-DD, defaults to the last 7 days), `campaign_id`, `group_by` (date, campaign, zone, country, creative, device_type, browser, os)

### Optimization

| Tool | Description | Required Parameters |
|------|-------------|-------------------|
| `find_underperforming_zones` | Zones spending money without converting (blacklist candidates) | `campaign_id` |
| `find_top_zones` | Best performing zones (whitelist candidates) | `campaign_id` |
| `find_scaling_opportunities` | Campaigns ready to scale (ROI and volume above your thresholds) | None |
| `auto_blacklist_zones` | Find and blacklist bad zones in one step (dry run by default) | `campaign_id` |

### Targeting

| Tool | Description | Required Parameters |
|------|-------------|-------------------|
| `add_to_whitelist` | Add zones to a campaign's whitelist | `campaign_id`, `zone_ids` |
| `add_to_blacklist` | Add zones to a campaign's blacklist | `campaign_id`, `zone_ids` |

### Account

| Tool | Description | Required Parameters |
|------|-------------|-------------------|
| `get_balance` | Check current account balance | None |
| `get_available_countries` | List all countries available for targeting | None |
| `get_ad_formats` | List the ad formats `create_campaign` supports | None |

### Added in 1.1

| Group | Tools |
|-------|-------|
| Bids | `get_campaign_rates`, `get_campaigns_rates`, `set_campaign_rate`, `get_zone_rates`, `set_zone_rate`, `delete_zone_rate` |
| Creatives | `list_creatives`, `create_creative`, `update_creative`, `start_creatives`, `stop_creatives` |
| Targeting | `get_campaign_targeting`, `set_campaign_targeting`, `set_sub_zone_targeting`, `set_sub_zone_other`, `get_targeting_options`, `list_collection_types`, `get_zone_groups`, `get_zone_group` |
| Other | `update_campaign_url` (sends the campaign back to moderation), `query_statistics` (filters and sorting on the server) |

`set_campaign_rate`, `set_campaign_targeting` and `set_sub_zone_other` replace what is there. Read the current values first.

### Two things to know about the API

- **`capping` is in seconds, not hours.** `frequency: 1, capping: 24` means one ad every 24 seconds. For one a day, use `capping: 86400`. The server refuses values under 3600.
- **`started_at` and `expired_at` go to the API as `dd/MM/YYYY`.** You can write `YYYY-MM-DD` and the server converts it.

### Moving from 1.0

- `create_campaign`: `ad_format` is now `format`, `bid_model` is `rate_model`, `daily_budget` and `total_budget` are `daily_amount` and `total_amount`, and `started_at` is required.
- `update_campaign`: `daily_budget` and `total_budget` are now `limit_daily_amount` and `limit_total_amount`. Bids go through `set_campaign_rate`, and status through `start_campaigns` and `stop_campaigns`.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Runtime | Python 3.10+ |
| Protocol | [Model Context Protocol](https://modelcontextprotocol.io), Python SDK `mcp` 1.x |
| HTTP Client | [httpx](https://www.python-httpx.org/) |
| Validation | [Pydantic](https://docs.pydantic.dev/) v2 |
| API | [PropellerAds SSP API v5](https://ssp-api.propellerads.com/v5) |
| Build System | [Hatchling](https://hatch.pypa.io/) |
| Transport | stdio (standard MCP transport) |

---

## Quick Start

### Prerequisites

1. **PropellerAds advertiser account with API access**
   - PropellerAds opens the API to accounts with at least $1,000 in total spend or deposit. Check your account if you are close to that line.
   - Get your API token: https://ssp.propellerads.com/#/app/profile
2. **Python 3.10+**
3. **Claude Desktop** or **Claude Code** (or any MCP-compatible client)

### Installation

The package is not on PyPI. Install it straight from GitHub:

```bash
pip install "git+https://github.com/JanNafta/propellerads-mcp.git"
```

Or from source, if you want to change the code:

```bash
git clone https://github.com/JanNafta/propellerads-mcp.git
cd propellerads-mcp
pip install -e .
```

Both install the `propellerads-mcp` command and the `propellerads_mcp` module. The server targets version 1.x of the MCP Python SDK, and the dependency is pinned below 2.0 for that reason.

### Set your API token

Export the environment variable in the shell or in your MCP client config:

```bash
export PROPELLERADS_API_TOKEN="your_api_token_here"
```

With a source install you can also copy `.env.example` to `.env` in the project root. The server loads it on start.

---

## Usage Examples

### Campaign Management

```
"Show me all my active campaigns sorted by ROI"

"Create a push campaign for my app install offer in Brazil with a $100 daily budget"

"Pause all campaigns with negative ROI in the last 7 days"

"Clone my best performing campaign to Mexico, Colombia, and Peru"
```

### Performance Analysis

```
"What's my campaign performance for the last week?"

"Compare this week's performance vs last week"

"Show me the top 10 zones by conversions for campaign 12345"

"Which creatives have CTR below 0.5%?"
```

### Optimization Workflows

```
"Find all zones spending over $50 without conversions and blacklist them"

"Show me campaigns ready for scaling, ROI above 50% with at least 10 conversions"

"Find top performing zones for my lead gen campaigns and add them to a whitelist"
```

### Daily Optimization Routine

```
1. "Show me yesterday's performance for all campaigns"
2. "Find and blacklist underperforming zones across all campaigns"
3. "Which campaigns are ready for scaling?"
4. "Increase budget by 50% for profitable campaigns"
```

---

## MCP Configuration

### Claude Desktop

Add to your Claude Desktop config file:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "propellerads": {
      "command": "python",
      "args": ["-m", "propellerads_mcp"],
      "env": {
        "PROPELLERADS_API_TOKEN": "your_api_token_here"
      }
    }
  }
}
```

If you installed into a virtualenv, put the full path to that environment's `python` in `command`. Restart Claude Desktop after saving the configuration.

### Claude Code

Add the MCP server to Claude Code using the CLI:

```bash
claude mcp add propellerads -- python -m propellerads_mcp
```

Make sure `PROPELLERADS_API_TOKEN` is set in your shell environment before launching Claude Code.

### Other MCP Clients

This server uses **stdio transport**, the standard MCP communication method. Any MCP-compatible client can connect by spawning the process:

```bash
python -m propellerads_mcp
```

The server reads `PROPELLERADS_API_TOKEN` from the environment. Pass it through the `env` configuration of your MCP client or set it in your shell.

---

## Project Structure

```
propellerads-mcp/
├── src/
│   └── propellerads_mcp/
│       ├── __init__.py       # Package init, version, exports
│       ├── __main__.py       # Module entry point (python -m)
│       ├── client.py         # PropellerAds API client (httpx-based)
│       └── server.py         # MCP server, tool definitions & handlers
├── tests/                    # Checks every tool against the v5 spec, no network
├── .env.example              # Environment variable template
├── .gitignore
├── LICENSE                   # MIT License
├── pyproject.toml            # Build config, dependencies, metadata
└── README.md
```

---

## Security and Permissions

| Aspect | Details |
|--------|---------|
| **Authentication** | Bearer token from `PROPELLERADS_API_TOKEN`, never hardcoded |
| **Read tools** | Only read data from your account |
| **Write tools** | Create, update, start, stop, clone, bids, targeting, creatives, whitelist and blacklist change your live account as soon as the client calls them. Keep tool approval switched on in your MCP client |
| **Auto-blacklist** | `dry_run` defaults to `true`, so the first call only previews the zones |
| **Rate limits** | The server does not throttle or retry. Long loops of calls can hit the PropellerAds API limits |
| **No data storage** | The server is stateless. Nothing is written to disk |

---

## Tests

```bash
pip install -e ".[test]"
pytest
```

The tests need no token and send nothing to PropellerAds.

---

## Contributing

Contributions are welcome:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/my-feature`)
3. **Commit** your changes (`git commit -m "Add my feature"`)
4. **Push** to your branch (`git push origin feature/my-feature`)
5. **Open** a Pull Request

For bugs and feature requests, please [open an issue](https://github.com/JanNafta/propellerads-mcp/issues).

---

## Author

**Jan Nafta**, performance marketer and user acquisition consultant. Founder of [Digital Nafta](https://digitalnafta.com).

I buy paid traffic on Meta, Google, TikTok, Apple Ads, programmatic DSPs and ad networks like PropellerAds and ExoClick, and I build the tools I wish I had. This server is one of them.

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Jan_Nafta-0A66C2?style=flat-square&logo=linkedin)](https://www.linkedin.com/in/jannafta-programmatic-performance-dsp-ssp-rtb/)
[![Website](https://img.shields.io/badge/Website-jannafta.com-000000?style=flat-square&logo=safari&logoColor=white)](https://jannafta.com)
[![Company](https://img.shields.io/badge/Company-digitalnafta.com-000000?style=flat-square)](https://digitalnafta.com)
[![GitHub](https://img.shields.io/badge/GitHub-JanNafta-181717?style=flat-square&logo=github)](https://github.com/JanNafta)

---

## Credits

Much of the v5 work in version 1.1 comes from [Boro Vukovic](https://github.com/TheBoroer/propellerads-mcp), who fixed his fork first. His commits are in the history of this repository under his name.

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.

Independent open source project. Not affiliated with or endorsed by PropellerAds.

---

<div align="center">

**[PropellerAds MCP](https://github.com/JanNafta/propellerads-mcp)**: open source tooling for media buyers.

</div>
