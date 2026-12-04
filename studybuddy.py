"""
StudyBuddy - Smart Study Planner and Workload Analyzer
------------------------------------------------------
A menu-driven console program that stores study tasks in a CSV file and
provides computational features:
  * priority scoring and ranking of tasks
  * automatic day-by-day study schedule (allocation)
  * deadline conflict detection
  * subject-wise summary (data analysis)
  * simple text bar-chart visualization
  * automatic report generation (TXT)

Data storage : tasks.csv
Report output: study_report.txt
"""

import csv
import os
from datetime import date, datetime, timedelta

# Files are stored next to this script, so it works no matter which folder
# VS Code (or the terminal) is running from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "tasks.csv")
REPORT_FILE = os.path.join(BASE_DIR, "study_report.txt")
FIELDS = ["id", "subject", "title", "deadline", "hours", "difficulty", "status"]
DATE_FORMAT = "%Y-%m-%d"
STATUS_PENDING = "Pending"
STATUS_DONE = "Done"
MAX_SCHEDULE_DAYS = 60          # planning horizon
EPS = 1e-9

# Built-in starter tasks (merged from tasks.csv). They are used automatically
# when tasks.csv is missing or empty, and then saved to tasks.csv.
DEFAULT_TASKS = [
    {"id": 1, "subject": "Programming", "title": "Python project prototype",
     "deadline": date(2026, 10, 7), "hours": 6.0, "difficulty": 4, "status": "Pending"},
    {"id": 2, "subject": "Maths", "title": "Calculus assignment 2",
     "deadline": date(2026, 10, 5), "hours": 4.0, "difficulty": 3, "status": "Pending"},
    {"id": 3, "subject": "Physics", "title": "Lab record - optics",
     "deadline": date(2026, 10, 9), "hours": 3.0, "difficulty": 2, "status": "Pending"},
    {"id": 4, "subject": "Programming", "title": "Practice loops worksheet",
     "deadline": date(2026, 10, 3), "hours": 2.0, "difficulty": 2, "status": "Pending"},
    {"id": 5, "subject": "EVS", "title": "Mini project report",
     "deadline": date(2026, 10, 12), "hours": 5.0, "difficulty": 3, "status": "Pending"},
    {"id": 6, "subject": "Maths", "title": "Revise matrices",
     "deadline": date(2026, 10, 15), "hours": 3.0, "difficulty": 4, "status": "Done"},
    {"id": 7, "subject": "Physics", "title": "Unit test 1 revision",
     "deadline": date(2026, 10, 6), "hours": 5.0, "difficulty": 5, "status": "Done"},
    {"id": 8, "subject": "English", "title": "Presentation slides",
     "deadline": date(2026, 10, 4), "hours": 2.0, "difficulty": 1, "status": "Done"},
]


# ---------------------------------------------------------------------------
# File handling
# ---------------------------------------------------------------------------
def load_tasks(filename=DATA_FILE):
    """Read tasks from CSV. Returns a list of dictionaries.
    A missing file gives an empty list; malformed rows are skipped."""
    tasks = []
    if not os.path.exists(filename):
        return tasks
    try:
        with open(filename, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    tasks.append({
                        "id": int(row["id"]),
                        "subject": row["subject"].strip(),
                        "title": row["title"].strip(),
                        "deadline": datetime.strptime(row["deadline"], DATE_FORMAT).date(),
                        "hours": float(row["hours"]),
                        "difficulty": int(row["difficulty"]),
                        "status": row["status"].strip() or STATUS_PENDING,
                    })
                except (KeyError, ValueError, TypeError, AttributeError):
                    print("Warning: skipped a corrupted row in", filename)
    except OSError as err:
        print("Could not read file:", err)
    return tasks


def save_tasks(tasks, filename=DATA_FILE):
    """Write all tasks to CSV."""
    try:
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            for t in tasks:
                row = dict(t)
                row["deadline"] = t["deadline"].strftime(DATE_FORMAT)
                writer.writerow(row)
        return True
    except OSError as err:
        print("Could not save file:", err)
        return False


def next_id(tasks):
    return max((t["id"] for t in tasks), default=0) + 1


# ---------------------------------------------------------------------------
# Input validation helpers
# ---------------------------------------------------------------------------
def parse_date(text):
    """Return a date or None if text is not a valid YYYY-MM-DD date."""
    try:
        return datetime.strptime(text.strip(), DATE_FORMAT).date()
    except (ValueError, AttributeError):
        return None


def parse_positive_float(text, maximum=24.0):
    try:
        value = float(text)
    except (ValueError, TypeError):
        return None
    return value if 0 < value <= maximum else None


def parse_int_in_range(text, low, high):
    try:
        value = int(text)
    except (ValueError, TypeError):
        return None
    return value if low <= value <= high else None


def ask_text(prompt):
    while True:
        value = input(prompt).strip().replace(",", " ")   # commas would break CSV
        if value:
            return value
        print("  Input cannot be empty.")


def ask_date(prompt, allow_past=False):
    while True:
        d = parse_date(input(prompt))
        if d is None:
            print("  Invalid date. Use YYYY-MM-DD (e.g. 2026-10-25).")
        elif not allow_past and d < date.today():
            print("  Deadline cannot be in the past.")
        else:
            return d


def ask_hours(prompt):
    while True:
        h = parse_positive_float(input(prompt))
        if h is None:
            print("  Enter a number greater than 0 and at most 24.")
        else:
            return h


def ask_int(prompt, low, high):
    while True:
        v = parse_int_in_range(input(prompt), low, high)
        if v is None:
            print(f"  Enter a whole number from {low} to {high}.")
        else:
            return v


# ---------------------------------------------------------------------------
# Computational feature 1: priority scoring and ranking
# ---------------------------------------------------------------------------
def urgency_points(deadline, today):
    """Points based on how close the deadline is."""
    days_left = (deadline - today).days
    if days_left < 0:
        return 10          # overdue
    if days_left <= 1:
        return 8
    if days_left <= 3:
        return 6
    if days_left <= 7:
        return 4
    return 2


def priority_score(task, today=None):
    """score = urgency points + 2 x difficulty + 0.5 x hours needed"""
    today = today or date.today()
    return round(urgency_points(task["deadline"], today)
                 + 2 * task["difficulty"]
                 + 0.5 * task["hours"], 2)


def priority_label(score):
    if score >= 18:
        return "HIGH"
    if score >= 12:
        return "MEDIUM"
    return "LOW"


def ranked_tasks(tasks, today=None):
    """Pending tasks sorted by priority score (highest first)."""
    today = today or date.today()
    pending = [t for t in tasks if t["status"] == STATUS_PENDING]
    return sorted(pending, key=lambda t: (-priority_score(t, today), t["deadline"]))


# ---------------------------------------------------------------------------
# Computational feature 2: scheduling / allocation + conflict detection
# ---------------------------------------------------------------------------
def build_schedule(tasks, daily_hours, today=None):
    """
    Allocate study hours day by day. Each day, the available hours are given to
    tasks in priority order. Returns (schedule, finish_dates):
      schedule     : {date: [(task_id, title, hours), ...]}
      finish_dates : {task_id: date or None if it cannot finish in the horizon}
    """
    today = today or date.today()
    order = ranked_tasks(tasks, today)
    remaining = {t["id"]: t["hours"] for t in order}
    titles = {t["id"]: t["title"] for t in order}
    schedule, finish = {}, {t["id"]: None for t in order}

    for offset in range(MAX_SCHEDULE_DAYS):
        if all(r <= EPS for r in remaining.values()):
            break
        day = today + timedelta(days=offset)
        capacity = daily_hours
        for t in order:
            tid = t["id"]
            if remaining[tid] > EPS and capacity > EPS:
                give = min(remaining[tid], capacity)
                schedule.setdefault(day, []).append((tid, titles[tid], round(give, 2)))
                remaining[tid] -= give
                capacity -= give
                if remaining[tid] <= EPS:
                    finish[tid] = day
    return schedule, finish


def detect_conflicts(tasks, daily_hours, today=None):
    """Return pending tasks that cannot be finished before their deadline."""
    today = today or date.today()
    _, finish = build_schedule(tasks, daily_hours, today)
    conflicts = []
    for t in ranked_tasks(tasks, today):
        done_on = finish[t["id"]]
        if done_on is None or done_on > t["deadline"]:
            conflicts.append((t, done_on))
    return conflicts


# ---------------------------------------------------------------------------
# Computational feature 3: summary / analysis and visualization
# ---------------------------------------------------------------------------
def subject_summary(tasks):
    """Dictionary: subject -> pending, done, pending hours, average difficulty."""
    summary = {}
    for t in tasks:
        s = summary.setdefault(t["subject"], {"pending": 0, "done": 0,
                                              "hours": 0.0, "diff_sum": 0, "count": 0})
        if t["status"] == STATUS_DONE:
            s["done"] += 1
        else:
            s["pending"] += 1
            s["hours"] += t["hours"]
        s["diff_sum"] += t["difficulty"]
        s["count"] += 1
    for s in summary.values():
        s["avg_difficulty"] = round(s["diff_sum"] / s["count"], 1)
    return summary


def bar_chart(summary, width=30):
    """Text bar chart of pending study hours per subject."""
    if not summary:
        return "No data."
    peak = max(s["hours"] for s in summary.values()) or 1
    lines = []
    for subject, s in sorted(summary.items(), key=lambda kv: -kv[1]["hours"]):
        bar = "#" * int(round(s["hours"] / peak * width))
        lines.append(f"{subject[:14]:<14} | {bar} {s['hours']:g}h")
    return "\n".join(lines)


def completion_rate(tasks):
    if not tasks:
        return 0.0
    done = sum(1 for t in tasks if t["status"] == STATUS_DONE)
    return round(done / len(tasks) * 100, 1)


def generate_report(tasks, daily_hours, today=None, filename=REPORT_FILE):
    """Create a TXT report and return its text."""
    today = today or date.today()
    lines = ["STUDYBUDDY - STUDY REPORT",
             f"Generated on: {today}",
             f"Daily study capacity: {daily_hours:g} hours", "",
             f"Total tasks    : {len(tasks)}",
             f"Completion rate: {completion_rate(tasks)}%", "",
             "PRIORITY RANKING (pending tasks)"]
    ranked = ranked_tasks(tasks, today)
    if not ranked:
        lines.append("  No pending tasks.")
    for i, t in enumerate(ranked, 1):
        sc = priority_score(t, today)
        lines.append(f"  {i}. {t['title']} ({t['subject']}) - due {t['deadline']}, "
                     f"score {sc} [{priority_label(sc)}]")
    lines += ["", "SUBJECT SUMMARY"]
    summary = subject_summary(tasks)
    for subj, s in summary.items():
        lines.append(f"  {subj}: {s['pending']} pending, {s['done']} done, "
                     f"{s['hours']:g}h left, avg difficulty {s['avg_difficulty']}")
    lines += ["", "WORKLOAD CHART", bar_chart(summary), "", "DEADLINE CONFLICTS"]
    conflicts = detect_conflicts(tasks, daily_hours, today)
    if not conflicts:
        lines.append("  None - all tasks can be finished on time.")
    for t, done_on in conflicts:
        when = str(done_on) if done_on else "beyond planning horizon"
        lines.append(f"  {t['title']}: due {t['deadline']}, earliest finish {when}")
    text = "\n".join(lines)
    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError as err:
        print("Could not write report:", err)
    return text


# ---------------------------------------------------------------------------
# Menu actions (user interface)
# ---------------------------------------------------------------------------
def show_tasks(tasks, today=None):
    if not tasks:
        print("\nNo tasks stored yet.")
        return
    today = today or date.today()
    print(f"\n{'ID':<4}{'Subject':<12}{'Title':<24}{'Deadline':<12}{'Hrs':<6}{'Diff':<6}{'Status'}")
    print("-" * 72)
    for t in sorted(tasks, key=lambda x: x["deadline"]):
        print(f"{t['id']:<4}{t['subject'][:11]:<12}{t['title'][:23]:<24}"
              f"{str(t['deadline']):<12}{t['hours']:<6g}{t['difficulty']:<6}{t['status']}")


def add_task_ui(tasks):
    print("\n--- Add a new task ---")
    task = {
        "id": next_id(tasks),
        "subject": ask_text("Subject: "),
        "title": ask_text("Task title: "),
        "deadline": ask_date("Deadline (YYYY-MM-DD): "),
        "hours": ask_hours("Estimated hours needed: "),
        "difficulty": ask_int("Difficulty (1-5): ", 1, 5),
        "status": STATUS_PENDING,
    }
    tasks.append(task)
    save_tasks(tasks)
    print("Task added.")


def find_task(tasks, task_id):
    for t in tasks:
        if t["id"] == task_id:
            return t
    return None


def mark_done_ui(tasks):
    show_tasks(tasks)
    if not tasks:
        return
    t = find_task(tasks, ask_int("\nTask ID to mark done: ", 1, 10**6))
    if t is None:
        print("No task with that ID.")
        return
    t["status"] = STATUS_DONE
    save_tasks(tasks)
    print("Marked as done.")


def delete_task_ui(tasks):
    show_tasks(tasks)
    if not tasks:
        return
    t = find_task(tasks, ask_int("\nTask ID to delete: ", 1, 10**6))
    if t is None:
        print("No task with that ID.")
        return
    if input(f"Delete '{t['title']}'? (y/n): ").strip().lower() == "y":
        tasks.remove(t)
        save_tasks(tasks)
        print("Deleted.")
    else:
        print("Cancelled.")


def show_ranking_ui(tasks):
    ranked = ranked_tasks(tasks)
    if not ranked:
        print("\nNo pending tasks.")
        return
    print("\n--- Priority ranking ---")
    for i, t in enumerate(ranked, 1):
        sc = priority_score(t)
        print(f"{i}. {t['title']} ({t['subject']}) due {t['deadline']}  "
              f"score {sc}  [{priority_label(sc)}]")


def show_schedule_ui(tasks, daily_hours):
    schedule, _ = build_schedule(tasks, daily_hours)
    if not schedule:
        print("\nNothing to schedule.")
        return
    print(f"\n--- Study schedule ({daily_hours:g} h/day) ---")
    for day in sorted(schedule):
        print(f"{day} ({day.strftime('%a')}):")
        for _, title, hrs in schedule[day]:
            print(f"    {hrs:g}h  {title}")
    conflicts = detect_conflicts(tasks, daily_hours)
    if conflicts:
        print("\nWARNING - deadline conflicts:")
        for t, done_on in conflicts:
            print(f"  '{t['title']}' is due {t['deadline']} but would finish "
                  f"{done_on if done_on else 'after the planning horizon'}.")
    else:
        print("\nNo deadline conflicts.")


def show_summary_ui(tasks):
    if not tasks:
        print("\nNo data to summarize.")
        return
    summary = subject_summary(tasks)
    print("\n--- Subject summary ---")
    for subj, s in summary.items():
        print(f"{subj}: {s['pending']} pending, {s['done']} done, "
              f"{s['hours']:g}h left, avg difficulty {s['avg_difficulty']}")
    print(f"\nOverall completion: {completion_rate(tasks)}%")
    print("\nPending hours per subject:")
    print(bar_chart(summary))


def change_capacity(current):
    print(f"\nCurrent daily capacity: {current:g} hours")
    return ask_hours("New daily study hours: ")


def menu():
    print("\n========== STUDYBUDDY ==========")
    print("1. Add task")
    print("2. View all tasks")
    print("3. Mark task as done")
    print("4. Delete task")
    print("5. Priority ranking")
    print("6. Generate study schedule + conflict check")
    print("7. Subject summary and chart")
    print("8. Generate report file")
    print("9. Change daily study hours")
    print("0. Exit")
    return input("Choose an option: ").strip()


def main():
    tasks = load_tasks()
    if not tasks:                       # no CSV found / empty -> use built-in tasks
        tasks = [dict(t) for t in DEFAULT_TASKS]
        save_tasks(tasks)
        print(f"Loaded {len(tasks)} starter tasks.")
    daily_hours = 4.0
    print("Welcome to StudyBuddy - Smart Study Planner")
    while True:
        try:
            choice = menu()
            if choice == "1":
                add_task_ui(tasks)
            elif choice == "2":
                show_tasks(tasks)
            elif choice == "3":
                mark_done_ui(tasks)
            elif choice == "4":
                delete_task_ui(tasks)
            elif choice == "5":
                show_ranking_ui(tasks)
            elif choice == "6":
                show_schedule_ui(tasks, daily_hours)
            elif choice == "7":
                show_summary_ui(tasks)
            elif choice == "8":
                generate_report(tasks, daily_hours)
                print(f"Report saved to {REPORT_FILE}")
            elif choice == "9":
                daily_hours = change_capacity(daily_hours)
            elif choice == "0":
                print("Goodbye! Your tasks are saved.")
                break
            else:
                print("Invalid option. Please enter a number from 0 to 9.")
        except (EOFError, KeyboardInterrupt):
            print("\nExiting. Your tasks are saved.")
            break


if __name__ == "__main__":
    main()
