import os
from datetime import datetime

from .config import BLU, BOLD, CYN, GRN, RED, YEL
from .processor import format_time


def print_report(reports, total_logged_seconds, started, total):
    L = f"{BOLD}{'─' * 60}"
    success_count = len(reports["success"])
    failed_count = len(reports["failed"])
    skipped_count = len(reports["skipped"])

    if failed_count == 0 and skipped_count == 0:
        status = f"{GRN}✅ Успех"
    elif success_count > 0:
        status = f"{YEL}⚠️ Есть ошибки"
    else:
        status = f"{RED}❌ Провал"

    print(f"\n{YEL}{L}")
    print(f"{BOLD}{YEL}  📊 Итоги: {status}")
    print(f"{YEL}{L}")
    print(f"{CYN}  📅 {started}")
    print(f"{BLU}  🧮 Задач: {total}   ✅ {success_count}   ⏭️  {skipped_count}   ❌ {failed_count}")
    print(f"{GRN}  🕒 Залогировано: {format_time(total_logged_seconds)}")
    print(f"{YEL}{L}")

    print(f"\n{YEL}{L}")
    print(f"{BOLD}{YEL}  📝 Записи:")
    print(f"{YEL}{L}")
    for item in reports["success"]:
        print(f"{GRN}  ✅ {item}")
    for item in reports["skipped"]:
        print(f"{YEL}  ⏭️  {item}")
    for item in reports["failed"]:
        print(f"{RED}  ❌ {item}")
    print(f"{YEL}{L}")


def save_report(reports, total_logged_seconds, started, total, dry_run, file_date, reports_dir):
    mode = " DRY-RUN" if dry_run else ""
    success_count = len(reports["success"])
    failed_count = len(reports["failed"])
    skipped_count = len(reports["skipped"])

    if failed_count == 0 and skipped_count == 0:
        status = "Успех"
    elif success_count > 0:
        status = "Есть ошибки"
    else:
        status = "Провал"

    base_name = f"{file_date.strftime('%d.%m.%Y')}_report.txt"
    report_filename = os.path.join(reports_dir, base_name)
    if os.path.exists(report_filename):
        # Keep the existing report: prefix the new one with the run time
        report_filename = os.path.join(reports_dir, f"{datetime.now().strftime('%H-%M-%S')}_{base_name}")
    with open(report_filename, "w", encoding="utf-8") as f:
        f.write(f"Глобальный отчет{mode}: {status}\n")
        f.write(f"Дата и время обрабатываемого дня: {started}\n")
        f.write(f"Обработано: {total}, Успешно: {success_count}, Пропущено: {skipped_count}, Ошибок: {failed_count}\n")
        f.write(f"Общая сумма залогированного времени: {format_time(total_logged_seconds)}\n\n")
        f.write("Отчет по записям:\n")
        for item in reports["success"]:
            f.write(f"Успех: {item}\n")
        for item in reports["skipped"]:
            f.write(f"Пропущено: {item}\n")
        for item in reports["failed"]:
            f.write(f"Ошибка: {item}\n")
    print(f"{GRN}📄 Отчет сохранен в {report_filename}")
