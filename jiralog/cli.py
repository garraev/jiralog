import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

from .config import (
    BBLU,
    BOLD,
    BRST,
    CYN,
    GRN,
    JIRA_API_TOKEN,
    JIRA_BASE_URL,
    JIRA_USERNAME,
    LOGS_DIR,
    RED,
    REPORTS_DIR,
    WHT,
    YEL,
)
from .jira import JiraError, add_worklog, get_day_total, worklog_exists
from .processor import (
    adjust_laps_to_full_minutes,
    format_time,
    group_laps,
    parse_issue_id,
    parse_task_text,
    parse_task_time,
)
from .report import print_report, save_report


def get_emoji(num):
    emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    return emojis[num - 1] if 1 <= num <= 10 else f"[{num}]"


def _try_parse_date(file_path):
    match = re.search(r"(\d{2}\.\d{2}\.\d{4})", os.path.basename(file_path))
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%d.%m.%Y").date()
    except ValueError:
        return None


def parse_date_from_filename(file_path):
    date = _try_parse_date(file_path)
    if date:
        return date
    print(f"{YEL}⚠️ Не удалось извлечь дату из имени файла.")
    if input("Использовать текущую дату? (y/n): ").lower() != "y":
        print(f"{RED}❌ Обработка отменена.")
        sys.exit(1)
    return datetime.now(timezone.utc).date()


def select_file():
    files = [f for f in os.listdir(LOGS_DIR) if f.endswith(".json")]
    if not files:
        print(f"{RED}❌ Нет JSON файлов в директории logs/.")
        return None, None

    files_with_date, files_without_date = [], []
    for f in files:
        date = _try_parse_date(os.path.join(LOGS_DIR, f))
        (files_with_date if date else files_without_date).append((date, f))

    files_with_date.sort(key=lambda x: x[0], reverse=True)
    files_without_date.sort(key=lambda x: x[1])
    sorted_files = files_with_date + files_without_date

    print(f"\n{BOLD}{YEL}{'─' * 60}")
    print(f"{BOLD}{YEL}  📁 Доступные файлы:")
    print(f"{BOLD}{YEL}{'─' * 60}")
    for i, (_, f) in enumerate(sorted_files, 1):
        print(f"{YEL}  {get_emoji(i)}  {f}")
    print(f"{BOLD}{YEL}{'─' * 60}")
    try:
        choice = int(input(f"{YEL}  ➡️  Введите номер файла: ")) - 1
        if 0 <= choice < len(sorted_files):
            date, name = sorted_files[choice]
            path = os.path.join(LOGS_DIR, name)
            if date is None:
                date = parse_date_from_filename(path)
            return path, date
        print(f"{RED}❌ Неверный выбор.")
    except ValueError:
        print(f"{RED}❌ Введите число.")
    return None, None


def load_json(file_path):
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"{RED}❌ Ошибка загрузки JSON: {e}")
        return None


def print_dry_run_banner():
    line = "─" * 60
    print(f"\n{BOLD}{RED} {line}")
    print(f"{BOLD}{RED}  ⚠️  Это симуляция — данные в Jira НЕ будут записаны  ⚠️")
    print(f"{BOLD}{RED} {line}\n")


def print_intro():
    logo = [
        "     ██╗██╗██████╗  █████╗ ██╗      ██████╗  ██████╗ ",
        "     ██║██║██╔══██╗██╔══██╗██║     ██╔═══██╗██╔════╝ ",
        "     ██║██║██████╔╝███████║██║     ██║   ██║██║  ███╗",
        "██   ██║██║██╔══██╗██╔══██║██║     ██║   ██║██║   ██║",
        "╚█████╔╝██║██║  ██║██║  ██║███████╗╚██████╔╝╚██████╔╝",
        " ╚════╝ ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝ ╚═════╝  ╚═════╝ ",
    ]
    WIDTH = 45
    INNER = WIDTH * 2 - 5
    border = f"{YEL}" + "✨" * WIDTH
    max_logo_w = max(len(line) for line in logo)
    logo_inner_w = max_logo_w + 4
    logo_left = (INNER - logo_inner_w) // 2
    logo_right = INNER - logo_left - logo_inner_w
    _logo_row = f"{YEL}✨{BBLU}{' ' * (INNER + 1)}{BRST}{YEL}✨"

    print(border)
    print(_logo_row)
    for line in logo:
        inner = f"  {line:<{max_logo_w}}  "
        print(f"{YEL}✨{BBLU} {' ' * logo_left}{WHT}{inner}{' ' * logo_right}{BRST}{YEL}✨")
    print(_logo_row)
    print(f"{YEL}✨{BBLU} {'':{INNER}}{BRST}{YEL}✨")
    print(
        f"{YEL}✨{BBLU} {WHT}Добро пожаловать в волшебный скрипт загрузки worklog в Atlassian Jira!               {BRST}{YEL}✨"
    )
    print(
        f"{YEL}✨{BBLU} {WHT}Этот инструмент поможет вам легко и безопасно добавить время работы из JSON файла.   {BRST}{YEL}✨"
    )
    print(
        f"{YEL}✨{BBLU} {WHT}С поддержкой dry-run, прогресс-бара и яркого цветного вывода.                        {BRST}{YEL}✨"
    )
    print(f"{YEL}✨{BBLU} {'':{INNER}}{BRST}{YEL}✨")
    print(f"{YEL}✨{BBLU} {BOLD}{WHT}{'Магия начинается! 🪄':^{INNER - 1}}{BRST}{YEL}✨")
    print(border)
    print()


def process_lap(lap, started, reports, dry_run_messages, dry_run=False):
    text = lap["text"]
    issue_id = parse_issue_id(text)
    if not issue_id:
        reports["failed"].append(f"Не найден ISSUE_ID в: {text}")
        return 0
    task_text = parse_task_text(text)
    time_spent_seconds = parse_task_time(lap)
    if time_spent_seconds <= 0 or not task_text.strip():
        reports["failed"].append(f"Недопустимые данные для {issue_id}: время={time_spent_seconds}, текст='{task_text}'")
        return 0
    try:
        if worklog_exists(issue_id, task_text, started):
            reports["skipped"].append(f"Worklog уже существует для {issue_id}: {task_text}")
            return 0
    except JiraError as e:
        reports["failed"].append(f"Ошибка проверки дублей для {issue_id}: {e}")
        return 0
    result = add_worklog(issue_id, started, time_spent_seconds, task_text, dry_run)
    if dry_run:
        dry_run_messages.append(result)
        reports["success"].append(f"Добавлен worklog для {issue_id}: {task_text} ({format_time(time_spent_seconds)})")
        return time_spent_seconds
    if result:
        reports["success"].append(f"Добавлен worklog для {issue_id}: {task_text} ({format_time(time_spent_seconds)})")
        return time_spent_seconds
    reports["failed"].append(f"Ошибка добавления worklog для {issue_id}: {task_text}")
    return 0


def main():
    if not JIRA_BASE_URL or not JIRA_USERNAME or not JIRA_API_TOKEN:
        print(f"{RED}❌ Ошибка: Установите переменные окружения JIRA_BASE_URL, JIRA_USERNAME и JIRA_API_TOKEN.")
        sys.exit(1)

    os.makedirs(LOGS_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)

    parser = argparse.ArgumentParser(description="Загрузка worklog в Jira из JSON файла.")
    parser.add_argument("--dry-run", action="store_true", help="Симуляция без реальных изменений")
    dry_run = parser.parse_args().dry_run

    print_intro()
    if dry_run:
        print_dry_run_banner()

    file_path, file_date = select_file()
    if not file_path:
        sys.exit(1)
    data = load_json(file_path)
    if not data:
        sys.exit(1)

    start_time = datetime.combine(file_date, datetime.min.time(), tzinfo=timezone.utc).replace(hour=6)
    started = start_time.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+0000"

    reports = {"success": [], "failed": [], "skipped": []}
    total_logged_seconds = 0
    dry_run_messages = []

    grouped_laps, invalid_laps = group_laps(data["laps"])
    grouped_laps = adjust_laps_to_full_minutes(grouped_laps)
    for lap in invalid_laps:
        reports["failed"].append(f"Не найден ISSUE_ID в: {lap['text']}")

    total = len(grouped_laps)
    print(f"\n{BOLD}{YEL}{'─' * 60}")
    print(f"{BOLD}{YEL}  🔄 Обработка задач:")
    print(f"{BOLD}{YEL}{'─' * 60}")
    for i, lap in enumerate(grouped_laps, 1):
        total_logged_seconds += process_lap(lap, started, reports, dry_run_messages, dry_run)
        print(f"{YEL}  ⏳ {i}/{total}  {lap['text']}")
    print(f"{BOLD}{YEL}{'─' * 60}")

    if dry_run:
        print(f"\n{BOLD}{CYN}{'─' * 60}")
        print(f"{BOLD}{CYN}  🔍 Что было бы записано в Jira:")
        print(f"{BOLD}{CYN}{'─' * 60}")
        for msg in dry_run_messages:
            print(f"{CYN}  {msg}")
        print(f"{BOLD}{CYN}{'─' * 60}\n")

    print_report(reports, total_logged_seconds, started, total)

    issue_keys = list(dict.fromkeys(parse_issue_id(lap["text"]) for lap in grouped_laps))
    actual = get_day_total(issue_keys, started)
    if actual is not None:
        print(f"\n{BOLD}{YEL}{'─' * 60}")
        if actual >= 8 * 3600:
            time_color = GRN
        elif actual >= 5 * 3600:
            time_color = YEL
        else:
            time_color = RED
        print(f"{BOLD}{CYN}  📡 Текущий итог в Jira: {BOLD}{time_color}{format_time(actual)}")
        print(f"{BOLD}{YEL}{'─' * 60}\n")

    if input("Сохранить отчет в файл? (y/n): ").lower() == "y":
        save_report(
            reports,
            total_logged_seconds,
            started,
            total,
            dry_run,
            file_date,
            REPORTS_DIR,
        )


if __name__ == "__main__":
    main()
