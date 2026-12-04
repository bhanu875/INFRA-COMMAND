from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class SimulationScenario(models.Model):
    """
    Saved What-If scenario modeling cost escalation and timeline shocks.
    """
    project = models.ForeignKey(
        'monitor.AreaProject',
        on_delete=models.CASCADE,
        related_name='simulations'
    )
    scenario_name = models.CharField(max_length=255)
    weather_days = models.PositiveIntegerField(
        default=0,
        help_text="Simulated site work stoppage days (weather, strikes, material delays, regulatory halts)"
    )
    land_months = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=Decimal('0.0'),
        help_text="Simulated land clearance hold-up in months"
    )
    material_inflation_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Material market inflation percentage (-5% to +35%)"
    )
    shift_multiplier = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=Decimal('1.0'),
        help_text="Workforce speed multiplier (1.0x, 1.5x, 2.0x)"
    )
    simulated_delay_days = models.PositiveIntegerField(
        default=0,
        help_text="Simulated net schedule slip in days"
    )
    revised_budget_cr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Revised projected outlay in Crores (INR)"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Simulation Scenario'
        verbose_name_plural = 'Simulation Scenarios'

    def __str__(self):
        return f"{self.project.project_code} - {self.scenario_name}"


class FundTrancheRelease(models.Model):
    """
    Capital disbursement schedule (Tranches 1 to 4) conditioned on verified physical milestone progress.
    """
    STATUS_CHOICES = [
        ('Released', 'Released'),
        ('Locked - Audit Hold', 'Locked - Audit Hold'),
        ('Pending Milestone', 'Pending Milestone'),
    ]

    project = models.ForeignKey(
        'monitor.AreaProject',
        on_delete=models.CASCADE,
        related_name='tranches'
    )
    tranche_number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(4)],
        help_text="Disbursement tranche stage (1 through 4)"
    )
    amount_cr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Tranche disbursement amount in Crores (INR)"
    )
    required_physical_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.00), MaxValueValidator(100.00)],
        help_text="Threshold physical completion required for fund release"
    )
    is_released = models.BooleanField(
        default=False,
        help_text="True if fund tranche has been cleared to contractor account."
    )
    release_status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Pending Milestone'
    )
    released_on = models.DateField(
        blank=True,
        null=True,
        help_text="Date on which tranche release was officially cleared."
    )

    class Meta:
        ordering = ['tranche_number']
        unique_together = ('project', 'tranche_number')
        verbose_name = 'Fund Tranche Release'
        verbose_name_plural = 'Fund Tranche Releases'

    def __str__(self):
        return f"{self.project.project_code} - Tranche {self.tranche_number} ({self.release_status})"
