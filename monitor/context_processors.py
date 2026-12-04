from decimal import Decimal
from django.db.models import Avg, Sum
from monitor.models import AreaProject


def global_jurisdiction_metrics(request):
    """
    Context processor providing jurisdiction-wide infrastructure summary metrics
    to every template across all 3 applications:
      - Total Active Projects (status != 'Completed')
      - Total Projects
      - Total Sanctioned Budget (₹ Cr)
      - Total Spent Funds (₹ Cr)
      - Global Physical Completion %
      - Fund Mismatch Alert Count (Financial % - Physical % >= 20)
      - Blocked Projects Count
    """
    all_projects = AreaProject.objects.all()
    active_projects = all_projects.exclude(status='Completed')

    budget_agg = all_projects.aggregate(
        total_sanctioned=Sum('sanctioned_budget_cr'),
        total_spent=Sum('spent_funds_cr'),
        avg_physical=Avg('physical_progress_pct')
    )

    total_sanctioned = budget_agg['total_sanctioned'] or Decimal('0.00')
    total_spent = budget_agg['total_spent'] or Decimal('0.00')
    avg_physical = budget_agg['avg_physical'] or Decimal('0.00')

    mismatch_count = sum(1 for p in all_projects if p.has_fund_mismatch)
    blocked_count = all_projects.filter(status='Blocked').count()

    metrics = {
        'total_active_projects': active_projects.count(),
        'total_projects': all_projects.count(),
        'total_sanctioned_budget_cr': round(float(total_sanctioned), 2),
        'total_spent_cr': round(float(total_spent), 2),
        'avg_physical_completion_pct': round(float(avg_physical), 2),
        'fund_mismatch_count': mismatch_count,
        'blocked_projects_count': blocked_count,
    }

    return {
        'global_metrics': metrics
    }
