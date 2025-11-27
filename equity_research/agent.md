# Project Overview

This project is an auto-initialized Python template managed by Poetry.
It provides a clean structure for configuration management using Dynaconf, along with support libraries like Jinja2 and pytz.

## 📁 Project Structure

```
project_root/
│
├── pyproject.toml               # Poetry configuration & dependencies
├── README.md                    # Project documentation
│
├── equity_research/               # Main Python package
│   ├── __init__.py
│   ├── omniconf.py              # Base configuration loader using Dynaconf
│   └── settings_file/           # Dynaconf settings directory
│       └── settings.toml        # Default configuration
│
└── tests/                       # Unit tests directory
```

## ✅ What Each File Does

### `equity_research/omniconf.py`
- Central config loader for the entire project
- Loads `settings.toml`
- Injects useful Jinja variables (`now`, timezone helpers)
- Sets base paths and timestamp values
- ✅ Initializes a global logger available across the project

To log messages:

```python
from equity_research.omniconf import logger
logger.info("This is a log message")
```

### `equity_research/settings_file/settings.toml`
- Contains default configuration values
- Uses Jinja2 templating inside Dynaconf
- Includes `logger_name` which is set to the project root name

Example:
```
[default]
now_iso = "@jinja {{this._get_now_iso(this.tz)}}"
start_ts = "@jinja {{this._get_start_ts(this.tz)}}"
tz = "Asia/Kolkata"
logger_name = "equity_research"
base_data_path = "@jinja {{this.home_dir}}/Data/EQUITY_RESEARCH"
```

If an AI agent needs to modify configuration behavior, it should edit:
- `equity_research/omniconf.py` for logic or environment variable handling
- `equity_research/settings_file/settings.toml` for changing configuration defaults

## 🔧 Extending the Project
- Add new settings in `equity_research/settings_file/settings.toml`
- Add new Python modules inside `equity_research/`
- Add tests inside `tests/`
