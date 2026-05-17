"""
Migration: Single-Coach Refactor

Changes:
1. Remove `coach` FK from CoachingSession (there is only one coach — the admin).
2. Remove `coach` FK from CoachAvailability (same reason).
3. Remove `hourly_rate` from Coach (not needed for a solo coach).
4. Update unique_together on CoachAvailability to drop the coach column.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('coaching', '0001_initial'),
    ]

    operations = [
        # ── CoachingSession: drop the coach FK ────────────────────────────────
        migrations.RemoveField(
            model_name='coachingsession',
            name='coach',
        ),

        # ── CoachAvailability: drop old unique_together that includes coach ───
        migrations.AlterUniqueTogether(
            name='coachavailability',
            unique_together=set(),
        ),

        # ── CoachAvailability: drop the coach FK ──────────────────────────────
        migrations.RemoveField(
            model_name='coachavailability',
            name='coach',
        ),

        # ── CoachAvailability: add new unique_together without coach ──────────
        migrations.AlterUniqueTogether(
            name='coachavailability',
            unique_together={('day_of_week', 'start_time', 'end_time')},
        ),

        # ── Coach: remove hourly_rate (not relevant for a solo coach) ─────────
        migrations.RemoveField(
            model_name='coach',
            name='hourly_rate',
        ),

        # ── Coach: update verbose_name ────────────────────────────────────────
        migrations.AlterModelOptions(
            name='coach',
            options={
                'verbose_name': 'Coach Profile',
                'verbose_name_plural': 'Coach Profile',
            },
        ),

        # ── CoachAvailability: update verbose_name ────────────────────────────
        migrations.AlterModelOptions(
            name='coachavailability',
            options={
                'ordering': ['day_of_week', 'start_time'],
                'verbose_name': 'Availability Slot',
                'verbose_name_plural': 'Availability Schedule',
            },
        ),
    ]
