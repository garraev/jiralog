import base64
from datetime import datetime

import requests

from .config import JIRA_API_TOKEN, JIRA_BASE_URL, JIRA_USERNAME, RED
from .processor import format_time


class JiraError(Exception):
    pass


def _build_headers():
    token = base64.b64encode(f"{JIRA_USERNAME}:{JIRA_API_TOKEN}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def extract_text_from_adf(node):
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    return "".join(extract_text_from_adf(c) for c in node.get("content", []))


def get_existing_worklogs(issue_key):
    url = f"{JIRA_BASE_URL}/rest/api/3/issue/{issue_key}/worklog"
    try:
        response = requests.get(url, headers=_build_headers(), timeout=10)
        if response.status_code == 200:
            return response.json().get("worklogs", [])
        raise JiraError(f"HTTP {response.status_code}")
    except requests.RequestException as e:
        raise JiraError(str(e)) from e


def _parse_dt(s):
    if not s:
        return None
    # Normalize: Z → +0000, +HH:MM → +HHMM
    if s.endswith("Z"):
        s = s[:-1] + "+0000"
    elif len(s) > 5 and s[-3] == ":" and s[-6] in ("+", "-"):
        s = s[:-3] + s[-2:]
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def worklog_exists(issue_key, comment_text, started):
    worklogs = get_existing_worklogs(issue_key)
    started_dt = _parse_dt(started)
    if not started_dt:
        return False
    return any(
        _parse_dt(wl.get("started", "")) == started_dt and extract_text_from_adf(wl.get("comment")) == comment_text
        for wl in worklogs
    )


def get_day_total(issue_keys, started):
    started_dt = _parse_dt(started)
    if not started_dt:
        return None
    total = 0
    for issue_key in issue_keys:
        try:
            for wl in get_existing_worklogs(issue_key):
                if _parse_dt(wl.get("started", "")) == started_dt:
                    total += wl.get("timeSpentSeconds", 0)
        except JiraError:
            pass
    return total


def add_worklog(issue_key, started, time_spent_seconds, comment_text, dry_run=False):
    comment_adf = {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": comment_text}]}],
    }
    if dry_run:
        return f"🔍 Worklog для {issue_key}: {comment_text} ({format_time(time_spent_seconds)})"
    url = f"{JIRA_BASE_URL}/rest/api/3/issue/{issue_key}/worklog"
    data = {
        "started": started,
        "timeSpentSeconds": time_spent_seconds,
        "comment": comment_adf,
    }
    try:
        response = requests.post(url, headers=_build_headers(), json=data, timeout=10)
        return response.status_code == 201
    except requests.RequestException as e:
        print(f"{RED}❌ Ошибка добавления worklog для {issue_key}: {e}")
        return False
