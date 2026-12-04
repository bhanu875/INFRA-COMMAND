from decimal import Decimal
from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class BuilderProfile(models.Model):
    """
    Profile linking an authenticated Django User account to an official
    prequalified Contractor company.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='builder_profile'
    )
    contractor = models.ForeignKey(
        'governance.Contractor',
        on_delete=models.CASCADE,
        related_name='builder_profiles'
    )
    designation = models.CharField(
        max_length=150,
        default='Project Site In-Charge',
        help_text="Builder corporate role or site designation"
    )
    phone = models.CharField(max_length=20, blank=True)
    badge_number = models.CharField(
        max_length=50,
        blank=True,
        help_text="Site engineer statutory authorization id"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['contractor__name', 'user__username']
        verbose_name = 'Builder Profile'
        verbose_name_plural = 'Builder Profiles'

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.contractor.name})"


class DailyProgressReport(models.Model):
    """
    Mandatory End-of-Day (EOD) Daily Progress Report (DPR) filed by builders
    documenting daily work accomplished, labor strength, and site impediments.
    """
    STATUS_CHOICES = [
        ('Submitted', 'Submitted (Pending Review)'),
        ('Verified by Engineer', 'Verified by Engineer'),
        ('Flagged Discrepancy', 'Flagged Discrepancy'),
    ]

    project = models.ForeignKey(
        'monitor.AreaProject',
        on_delete=models.CASCADE,
        related_name='builder_dprs'
    )
    contractor = models.ForeignKey(
        'governance.Contractor',
        on_delete=models.CASCADE,
        related_name='builder_dprs'
    )
    submitted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='submitted_dprs'
    )
    report_date = models.DateField(default=timezone.now)
    milestone_stage = models.ForeignKey(
        'monitor.MilestoneStage',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='builder_dprs'
    )
    work_summary = models.TextField(
        help_text="Detailed narrative of concrete, earthwork, assembly, or structural works completed today"
    )
    skilled_workers = models.PositiveIntegerField(
        default=0,
        help_text="Masons, welders, crane operators, fitters on site today"
    )
    unskilled_workers = models.PositiveIntegerField(
        default=0,
        help_text="General helpers, earth laborers on site today"
    )
    machinery_deployed = models.CharField(
        max_length=255,
        blank=True,
        help_text="Active machinery deployed (e.g. 2 Batching Plants, 1 Piling Rig, 4 Tippers)"
    )
    progress_increment_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
        help_text="Self-reported physical progress advance achieved today (%)"
    )
    roadblocks_encountered = models.TextField(
        blank=True,
        help_text="Weather delays, material shortages, utility collisions, or land clearance disputes"
    )
    site_photo = models.ImageField(
        upload_to='builder_dpr/',
        blank=True,
        null=True,
        help_text="High-resolution time-stamped photo from site"
    )
    verification_status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Submitted'
    )
    engineer_notes = models.TextField(
        blank=True,
        help_text="Official supervising engineer review and audit remarks"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-report_date', '-created_at']
        verbose_name = 'Daily Progress Report (EOD Log)'
        verbose_name_plural = 'Daily Progress Reports (EOD Logs)'

    def __str__(self):
        return f"EOD Log: {self.project.project_code} - {self.report_date} ({self.contractor.name})"

    @property
    def total_manpower(self):
        return self.skilled_workers + self.unskilled_workers


class NoticeResponse(models.Model):
    """
    Formal legal response submitted by the builder to an official
    15-Day Show-Cause Notice or Planned Audit directive.
    """
    notice = models.ForeignKey(
        'governance.ShowCauseNotice',
        on_delete=models.CASCADE,
        related_name='builder_responses'
    )
    contractor = models.ForeignKey(
        'governance.Contractor',
        on_delete=models.CASCADE,
        related_name='notice_responses'
    )
    submitted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    formal_explanation = models.TextField(
        help_text="Factual explanation in defense of cited delay, fund gap, or defect"
    )
    corrective_action_plan = models.TextField(
        help_text="Time-bound labor acceleration, revised work breakdown, or procurement plan"
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']
        verbose_name = 'Notice Response'
        verbose_name_plural = 'Notice Responses'

    def __str__(self):
        return f"Response to Docket {self.notice.notice_number} by {self.contractor.name}"
