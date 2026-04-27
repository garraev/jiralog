import math
import re


def parse_issue_id(text):
    match = re.match(r"([A-Z]+-\d+)", text)
    return match.group(1) if match else None


def parse_task_text(text):
    return re.sub(r"^[A-Z]+-\d+\s*", "", text).strip()


def parse_task_time(lap):
    return lap["diff"] // 1000


def format_time(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours:02d}:{minutes:02d}"


def group_laps(laps):
    grouped = {}
    invalid = []
    for lap in laps:
        issue_id = parse_issue_id(lap["text"])
        if not issue_id:
            invalid.append(lap)
            continue
        task_text = parse_task_text(lap["text"])
        key = (issue_id, task_text)
        if key not in grouped:
            grouped[key] = {"text": lap["text"], "diff": 0}
        grouped[key]["diff"] += lap["diff"]
    return list(grouped.values()), invalid


def adjust_laps_to_full_minutes(laps):
    # Jira truncates each worklog to whole minutes — compensate by rounding up
    # laps with the largest second remainders
    total_seconds = sum(lap["diff"] // 1000 for lap in laps)
    target_minutes = math.ceil(total_seconds / 60)
    adjusted = [dict(lap) for lap in laps]
    current_minutes = sum((lap["diff"] // 1000) // 60 for lap in adjusted)
    deficit = target_minutes - current_minutes
    if deficit <= 0:
        return adjusted
    order = sorted(range(len(adjusted)), key=lambda i: (adjusted[i]["diff"] // 1000) % 60, reverse=True)
    for i in range(min(deficit, len(order))):
        idx = order[i]
        seconds = adjusted[idx]["diff"] // 1000
        adjusted[idx]["diff"] = ((seconds // 60) + 1) * 60 * 1000
    return adjusted
