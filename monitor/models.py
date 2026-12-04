import datetime
from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class AreaProject(models.Model):
    """
    Zonal infrastructure project tracking physical and financial delivery.
    """
    ZONE_CHOICES = [
        ('North Zone', 'North Zone'),
        ('South Zone', 'South Zone'),
        ('East Corridor', 'East Corridor'),
        ('West Industrial', 'West Industrial'),
        ('Central Ward', 'Central Ward'),
    ]

    SECTOR_CHOICES = [
        ('Roads & Bridges', 'Roads & Bridges'),
        ('Water Supply', 'Water Supply'),
        ('Smart Power Grid', 'Smart Power Grid'),
        ('Healthcare Infra', 'Healthcare Infra'),
        ('Railways & Metro', 'Railways & Metro'),
    ]

    STATUS_CHOICES = [
        ('On Track', 'On Track'),
        ('Delayed', 'Delayed'),
        ('Blocked', 'Blocked'),
        ('Completed', 'Completed'),
    ]

    title = models.CharField(max_length=255)
    project_code = models.CharField(max_length=50, unique=True)
    public_slug = models.SlugField(max_length=120, unique=True, blank=True)
    area_zone = models.CharField(max_length=50, choices=ZONE_CHOICES)
    sector = models.CharField(max_length=50, choices=SECTOR_CHOICES)
    contractor = models.ForeignKey(
        'governance.Contractor',
        on_delete=models.CASCADE,
        related_name='projects'
    )
    chief_engineer = models.CharField(max_length=255)
    location_landmark = models.CharField(max_length=255)

    sanctioned_budget_cr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Sanctioned budget in Crores (INR)"
    )
    released_funds_cr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Funds released to date in Crores (INR)"
    )
    spent_funds_cr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Funds spent to date in Crores (INR)"
    )
    physical_progress_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0.00), MaxValueValidator(100.00)],
        help_text="Physical completion percentage (0.00 - 100.00)"
    )
    start_date = models.DateField()
    target_deadline = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='On Track'
    )
    daily_penalty_rate_lakhs = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Daily delay penalty in Lakhs (INR)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Area Project'
        verbose_name_plural = 'Area Projects'

    def __str__(self):
        return f"[{self.project_code}] {self.title}"

    def save(self, *args, **kwargs):
        if not self.public_slug:
            self.public_slug = slugify(f"{self.project_code}-{self.title}")[:110]
        super().save(*args, **kwargs)

    @property
    def financial_progress_pct(self):
        """Percentage of sanctioned budget spent."""
        if self.sanctioned_budget_cr and self.sanctioned_budget_cr > 0:
            pct = (float(self.spent_funds_cr) / float(self.sanctioned_budget_cr)) * 100
            return round(pct, 2)
        return 0.00

    @property
    def fund_gap_pct(self):
        """Difference between financial utilization and actual physical completion."""
        return round(float(self.financial_progress_pct) - float(self.physical_progress_pct), 2)

    @property
    def has_fund_mismatch(self):
        """True if financial progress exceeds physical progress by 20% or more."""
        return (float(self.financial_progress_pct) - float(self.physical_progress_pct)) >= 20.0

    @property
    def delay_days(self):
        """Calculates days past deadline if not yet completed."""
        today = timezone.localdate()
        if self.status != 'Completed' and self.target_deadline and today > self.target_deadline:
            return (today - self.target_deadline).days
        return 0

    @property
    def total_penalty_lakhs(self):
        """Calculates cumulative penalty based on delay days and daily penalty rate."""
        return round(self.delay_days * float(self.daily_penalty_rate_lakhs), 2)

    @property
    def active_blocker(self):
        """Returns active blocker reason string from the first blocked milestone stage if any."""
        blocked_stage = self.milestones.filter(is_blocked=True).first()
        if blocked_stage:
            return blocked_stage.blocker_reason or f"Halted at Stage {blocked_stage.stage_order}: {blocked_stage.title}"
        return None

    def recalculate_progress(self, save=True):
        """Averages progress across all associated milestone stages."""
        milestones = self.milestones.all()
        if milestones.exists():
            avg = sum(float(m.progress_pct) for m in milestones) / milestones.count()
            self.physical_progress_pct = Decimal(str(round(avg, 2)))
        else:
            self.physical_progress_pct = Decimal('0.00')

        if save:
            self.save(update_fields=['physical_progress_pct'])
        return self.physical_progress_pct


class MilestoneStage(models.Model):
    """
    Project execution phase (1 through 5) with progress tracking and blocker alerts.
    """
    project = models.ForeignKey(
        AreaProject,
        on_delete=models.CASCADE,
        related_name='milestones'
    )
    title = models.CharField(max_length=255)
    stage_order = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Stage sequence number (1-5)"
    )
    progress_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0.00), MaxValueValidator(100.00)],
        help_text="Stage completion percentage"
    )
    is_blocked = models.BooleanField(default=False)
    blocker_reason = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['stage_order']
        unique_together = ('project', 'stage_order')
        verbose_name = 'Milestone Stage'
        verbose_name_plural = 'Milestone Stages'

    def __str__(self):
        return f"{self.project.project_code} - Stage {self.stage_order}: {self.title}"

    def recalculate_stage(self, save=True):
        """Calculates stage progress percentage from completed subtasks."""
        subtasks = self.subtasks.all()
        total = subtasks.count()
        if total > 0:
            completed = subtasks.filter(is_completed=True).count()
            self.progress_pct = Decimal(str(round((completed / total) * 100, 2)))
        if save:
            self.save(update_fields=['progress_pct'])
        return self.progress_pct


class SubTask(models.Model):
    """
    Granular task within a milestone stage.
    """
    milestone = models.ForeignKey(
        MilestoneStage,
        on_delete=models.CASCADE,
        related_name='subtasks'
    )
    title = models.CharField(max_length=255)
    estimated_days = models.PositiveIntegerField(default=1)
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ['id']
        verbose_name = 'Sub-Task'
        verbose_name_plural = 'Sub-Tasks'

    def __str__(self):
        status_str = 'Completed' if self.is_completed else 'Pending'
        return f"{self.title} [{status_str}]"


class InspectionLog(models.Model):
    """
    Site audit log recorded by government inspectors.
    """
    project = models.ForeignKey(
        AreaProject,
        on_delete=models.CASCADE,
        related_name='inspections'
    )
    inspector_name = models.CharField(max_length=255)
    inspection_date = models.DateField()
    physical_pct_recorded = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.00), MaxValueValidator(100.00)],
        help_text="Progress verified on site during audit"
    )
    site_condition_tag = models.CharField(max_length=100)
    remarks = models.TextField(blank=True, default='')
    photo = models.ImageField(upload_to='inspection_photos/', blank=True, null=True)

    class Meta:
        ordering = ['-inspection_date']
        verbose_name = 'Inspection Log'
        verbose_name_plural = 'Inspection Logs'

    def __str__(self):
        return f"Audit on {self.inspection_date} by {self.inspector_name} ({self.site_condition_tag})"


class PlannedAudit(models.Model):
    """
    Official scheduled inspection and advance notice dispatched to contractor.
    """
    AUDIT_TYPE_CHOICES = [
        ('Statutory Milestone Verification', 'Statutory Milestone Verification'),
        ('Financial Discrepancy Forensic Audit', 'Financial Discrepancy Forensic Audit'),
        ('Quality & Materials Compliance', 'Quality & Materials Compliance'),
        ('Citizen Ground-Truth Inquiry', 'Citizen Ground-Truth Inquiry'),
        ('Routine Surprise Vigilance', 'Routine Surprise Vigilance'),
    ]
    STATUS_CHOICES = [
        ('Scheduled', 'Scheduled'),
        ('Notice Dispatched', 'Notice Dispatched'),
        ('Completed', 'Completed'),
        ('Postponed', 'Postponed'),
    ]

    notice_code = models.CharField(max_length=64, unique=True)
    project = models.ForeignKey(
        AreaProject,
        on_delete=models.CASCADE,
        related_name='planned_audits'
    )
    audit_type = models.CharField(
        max_length=64,
        choices=AUDIT_TYPE_CHOICES,
        default='Statutory Milestone Verification'
    )
    scheduled_date = models.DateField()
    scheduled_time = models.TimeField(default=datetime.time(10, 0))
    lead_auditor = models.CharField(max_length=255)
    auditor_designation = models.CharField(
        max_length=255,
        default='Superintending Engineer (Vigilance & Quality)'
    )
    mandatory_attendees = models.CharField(
        max_length=255,
        default='Project Director, Quality Control In-Charge, Resident Site Engineer'
    )
    required_documents = models.TextField(
        default='Measurement Book (MB), Concrete Cube Test Slips, Steel Mill Test Reports, Labor Muster Rolls'
    )
    special_instructions = models.TextField(blank=True, default='')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='Scheduled')
    dispatched_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-scheduled_date', '-scheduled_time']
        verbose_name = 'Planned Audit & Notice'
        verbose_name_plural = 'Planned Audits & Notices'

    def __str__(self):
        return f"[{self.notice_code}] {self.project.project_code} - {self.audit_type} on {self.scheduled_date}"
