"""
utils/pagination.py
-------------------
Server-enforced pagination helper with a strict maximum page size.
"""

import math
from flask import request

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def parse_pagination(default_per_page: int = DEFAULT_PAGE_SIZE, max_per_page: int = MAX_PAGE_SIZE) -> tuple[int, int]:
    """
    Read page & per_page (or legacy `limit`) from query string.
    Always clamps page >= 1 and 1 <= per_page <= max_per_page.
    """
    page = request.args.get("page", default=1, type=int) or 1
    page = max(1, page)

    raw_limit = request.args.get("per_page", type=int)
    if raw_limit is None:
        raw_limit = request.args.get("limit", type=int)
    if raw_limit is None:
        per_page = default_per_page
    else:
        per_page = max(1, min(raw_limit, max_per_page))
    return page, per_page


def apply_pagination_headers(response, total: int, page: int, per_page: int):
    """Attach standard pagination metadata headers without breaking JSON shapes."""
    total_pages = max(1, math.ceil(total / per_page)) if per_page > 0 else 1
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Page"] = str(page)
    response.headers["X-Per-Page"] = str(per_page)
    response.headers["X-Total-Pages"] = str(total_pages)
    return response
