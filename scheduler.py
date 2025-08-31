from datetime import datetime, timedelta
import database

def generate_schedule(user_id):
    """
    Generates a schedule including tasks based on their estimated and completed pomodoros.
    """
    # 1. Fetch all items
    tasks = database.get_incomplete_tasks_for_user(user_id)
    reviews = database.get_pending_reviews_for_user(user_id)
    settings = database.get_user_settings(user_id)

    # 2. Create a unified list of "schedulable items"
    schedulable_items = []
    
    for task in tasks:
        # Calculate remaining study sessions for this task
        remaining_sessions = task['estimated_pomodoros'] - task['completed_pomodoros']
        
        # Add one entry for each remaining session
        for i in range(remaining_sessions):
            schedulable_items.append({
                "id": task['id'], # Pass task ID to identify it later
                "name": task['name'],
                "subject": task['subject'],
                "due_date": datetime.fromisoformat(task['deadline'].split('T')[0]),
                "priority": task['priority'],
                "type": "Task"
            })

    for review in reviews:
        schedulable_items.append({
            "id": review['id'], # Pass review ID
            "name": f"Review: {review['original_task_name']}",
            "subject": review['original_subject'],
            "due_date": datetime.fromisoformat(review['review_date']),
            "priority": 4,  # High priority for reviews
            "type": "Review"
        })

    # 3. Sort the unified list
    schedulable_items.sort(key=lambda x: (x['due_date'], -x['priority']))

    if not schedulable_items:
        return [("Now", "No tasks or reviews to schedule.")]

    # 4. Generate the schedule (logic is similar to before)
    pomodoro_duration = settings.get('pomodoro_duration', 25)
    short_break = settings.get('short_break', 5)
    long_break = settings.get('long_break', 15)
    availability = settings.get('availability', {})
    available_hours_per_day = {int(k): v for k, v in availability.items()}

    schedule = []
    pomodoros_completed_today = 0
    current_time = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

    for day_offset in range(14):
        day_to_schedule = current_time + timedelta(days=day_offset)
        day_of_week = day_to_schedule.weekday()

        day_settings = available_hours_per_day.get(day_of_week)
        if day_settings and day_settings['active']:
            start_hour, start_minute = map(int, day_settings['start'].split(':'))
            end_hour, end_minute = map(int, day_settings['end'].split(':'))
            
            schedule_time = day_to_schedule.replace(hour=start_hour, minute=start_minute)
            end_of_day = day_to_schedule.replace(hour=end_hour, minute=end_minute)
            
            while schedulable_items and schedule_time < end_of_day:
                current_item = schedulable_items[0]
                
                if current_item['due_date'].date() > day_to_schedule.date():
                    break 

                if schedule_time + timedelta(minutes=pomodoro_duration) > end_of_day:
                    break

                schedule.append((
                    schedule_time.strftime('%Y-%m-%d %H:%M'),
                    f"{current_item['type'].upper()}: {current_item['name']} ({current_item['subject']})"
                ))
                schedule_time += timedelta(minutes=pomodoro_duration)
                pomodoros_completed_today += 1
                
                break_duration = long_break if pomodoros_completed_today % 4 == 0 else short_break
                break_name = "Long Break" if pomodoros_completed_today % 4 == 0 else "Short Break"
                
                if schedule_time + timedelta(minutes=break_duration) <= end_of_day:
                    schedule.append((
                        schedule_time.strftime('%Y-%m-%d %H:%M'),
                        f"BREAK: {break_name} ({break_duration} mins)"
                    ))
                    schedule_time += timedelta(minutes=break_duration)

                schedulable_items.pop(0)

    if not schedule:
        return [("Now", "Could not fit any tasks or reviews into your available schedule.")]

    return schedule
