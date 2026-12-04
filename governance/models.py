from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Contractor(models.Model):
    """
    Contracting firm responsible for executing infrastructure works across the jurisdiction.
    """
    name = models.CharField(max_length=255)
    registration_id = models.CharField(max_length=100, unique=True)
    contact_person = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    reliability_score = models.IntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Reliability index from 0 to 100"
    )
    quality_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=5.00,
        validators=[MinValueValidator(0.00), MaxValueValidator(5.00)],
        help_text="Contractor rating on a 0.00 to 5.00 scale"
    )
    is_blacklisted = models.BooleanField(
        default=False,
        help_text="Designates whether the contractor is debarred from government bidding."
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'Contractor'
        verbose_name_plural = 'Contractors'

    def __str__(self):
        status = " [BLACKLISTED]" if self.is_blacklisted else ""
        return f"{self.name} ({self.registration_id}){status}"


class ShowCauseNotice(models.Model):
    """
    Statutory contractual warning issued to contractors for schedule slips,
    liquidated damages, or physical-financial fund discrepancies.
    """
    VIOLATION_CHOICES = [
        ('Delay Overrun', 'Delay Overrun'),
        ('Fund Mismatch', 'Fund Mismatch'),
        ('Quality Defect', 'Quality Defect'),
        ('Safety Breach', 'Safety Breach'),
    ]

    notice_number = models.CharField(max_length=100, unique=True)
    project = models.ForeignKey(
        'monitor.AreaProject',
        on_delete=models.CASCADE,
        related_name='show_cause_notices'
    )
    contractor = models.ForeignKey(
        Contractor,
        on_delete=models.CASCADE,
        related_name='show_cause_notices'
    )
    issued_date = models.DateField(default=timezone.localdate)
    delay_days_cited = models.PositiveIntegerField(default=0)
    penalty_lakhs = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Liquidated damages penalty in Lakhs (INR)"
    )
    violation_type = models.CharField(
        max_length=50,
        choices=VIOLATION_CHOICES
    )
    official_remarks = models.TextField(help_text="Detailed audit findings and statutory clauses cited.")
    response_deadline = models.DateField(help_text="Date by which formal written representation is required.")

    class Meta:
        ordering = ['-issued_date']
        verbose_name = 'Show Cause Notice'
        verbose_name_plural = 'Show Cause Notices'

    def __str__(self):
        return f"[{self.notice_number}] {self.contractor.name} - {self.violation_type}"


class CitizenVerification(models.Model):
    """
    Public ground-truth observation logged through the Public Citizen Verification Beacon.
    """
    OBSERVATION_CHOICES = [
        ('Work Actively Moving', 'Work Actively Moving'),
        ('Site Idle / No Workers', 'Site Idle / No Workers'),
        ('Quality Issue Spotted', 'Quality Issue Spotted'),
    ]

    project = models.ForeignKey(
        'monitor.AreaProject',
        on_delete=models.CASCADE,
        related_name='citizen_verifications'
    )
    citizen_name = models.CharField(max_length=255)
    locality = models.CharField(max_length=255)
    observation_status = models.CharField(
        max_length=50,
        choices=OBSERVATION_CHOICES
    )
    comment = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Citizen Verification'
        verbose_name_plural = 'Citizen Verifications'

    def __str__(self):
        return f"{self.citizen_name} - {self.project.project_code} ({self.observation_status})"
