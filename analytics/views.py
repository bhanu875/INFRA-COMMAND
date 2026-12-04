import csv
import datetime
import json
from decimal import Decimal
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.db import models

from monitor.models import AreaProject, InspectionLog, PlannedAudit
from governance.models import Contractor, ShowCauseNotice, CitizenVerification
from .models import FundTrancheRelease, SimulationScenario


# ------------------------------------------------------------------------------
# 0. Executive Visual Analytics Dashboard (/analytics/)
# ------------------------------------------------------------------------------

def _build_portfolio_analytics_data():
    """
    Central helper to aggregate portfolio analytics, grouped charts data,
    sector breakdowns, and contractor metrics.
    """
    projects = list(
        AreaProject.objects.select_related('contractor')
        .prefetch_related('tranches', 'inspections')
        .all()
        .order_by('project_code')
    )
    contractors = list(Contractor.objects.all().order_by('name'))

    total_projects = len(projects)
    total_sanctioned_cr = sum(p.sanctioned_budget_cr for p in projects) if projects else Decimal('0.00')
    total_spent_cr = sum(p.spent_funds_cr for p in projects) if projects else Decimal('0.00')
    total_released_cr = sum(p.released_funds_cr for p in projects) if projects else Decimal('0.00')
    avg_physical_pct = round(float(sum(p.physical_progress_pct for p in projects) / total_projects), 1) if total_projects else 0.0

    fund_mismatch_count = sum(1 for p in projects if p.has_fund_mismatch)
    delayed_count = sum(1 for p in projects if p.status == 'Delayed')
    blocked_count = sum(1 for p in projects if p.status == 'Blocked')
    on_track_count = sum(1 for p in projects if p.status == 'On Track')
    completed_count = sum(1 for p in projects if p.status == 'Completed')

    # Serialized Project Records for Grouped Charts
    projects_data = []
    for p in projects:
        spent_pct = float(p.financial_progress_pct)
        phys_pct = float(p.physical_progress_pct)
        gap = float(p.fund_gap_pct)
        projects_data.append({
            'id': p.id,
            'code': p.project_code,
            'title': p.title,
            'zone': p.area_zone,
            'sector': p.sector,
            'status': p.status,
            'sanctioned_cr': float(p.sanctioned_budget_cr),
            'spent_cr': float(p.spent_funds_cr),
            'released_cr': float(p.released_funds_cr),
            'financial_spent_pct': spent_pct,
            'physical_progress_pct': phys_pct,
            'variance_pct': gap,
            'has_mismatch': p.has_fund_mismatch,
            'delay_days': p.delay_days,
            'contractor': p.contractor.name,
            'dossier_url': f'/project/{p.pk}/',
        })

    # Sector Breakdown
    sector_dict = {}
    for choice in AreaProject.SECTOR_CHOICES:
        sector_dict[choice[0]] = {
            'sector': choice[0],
            'count': 0,
            'sanctioned_cr': 0.0,
            'spent_cr': 0.0,
            'progress_sum': 0.0,
            'mismatches': 0,
        }

    for p in projects:
        sec = p.sector
        if sec in sector_dict:
            sector_dict[sec]['count'] += 1
            sector_dict[sec]['sanctioned_cr'] += float(p.sanctioned_budget_cr)
            sector_dict[sec]['spent_cr'] += float(p.spent_funds_cr)
            sector_dict[sec]['progress_sum'] += float(p.physical_progress_pct)
            if p.has_fund_mismatch:
                sector_dict[sec]['mismatches'] += 1

    sector_list = []
    for s_name, data in sector_dict.items():
        avg_p = round(data['progress_sum'] / data['count'], 1) if data['count'] > 0 else 0.0
        sector_list.append({
            'sector': s_name,
            'count': data['count'],
            'sanctioned_cr': round(data['sanctioned_cr'], 2),
            'spent_cr': round(data['spent_cr'], 2),
            'avg_progress_pct': avg_p,
            'mismatches': data['mismatches'],
        })

    # Zone Breakdown (Stacked Status Counts)
    zone_dict = {}
    for choice in AreaProject.ZONE_CHOICES:
        zone_dict[choice[0]] = {
            'zone': choice[0],
            'total': 0,
            'on_track': 0,
            'delayed': 0,
            'blocked': 0,
            'completed': 0,
            'sanctioned_cr': 0.0,
            'spent_cr': 0.0,
        }

    for p in projects:
        zn = p.area_zone
        if zn in zone_dict:
            zone_dict[zn]['total'] += 1
            zone_dict[zn]['sanctioned_cr'] += float(p.sanctioned_budget_cr)
            zone_dict[zn]['spent_cr'] += float(p.spent_funds_cr)
            status_key = p.status.lower().replace(' ', '_')
            if status_key in zone_dict[zn]:
                zone_dict[zn][status_key] += 1

    zone_list = list(zone_dict.values())

    # Contractor Performance
    contractor_list = []
    for c in contractors:
        c_projects = [p for p in projects if p.contractor_id == c.id]
        c_proj_count = len(c_projects)
        c_avg_prog = round(float(sum(p.physical_progress_pct for p in c_projects) / c_proj_count), 1) if c_proj_count else 0.0
        contractor_list.append({
            'name': c.name,
            'reliability_score': c.reliability_score,
            'quality_rating': float(c.quality_rating),
            'quality_scaled': round(float(c.quality_rating) * 20.0, 1),
            'project_count': c_proj_count,
            'avg_progress_pct': c_avg_prog,
            'is_blacklisted': c.is_blacklisted,
        })

    # Portfolio Cumulative Velocity / S-Curve Trend
    # Baseline comparison across timeline checkpoints
    timeline_months = ['Jan 2026', 'Feb 2026', 'Mar 2026', 'Apr 2026', 'May 2026', 'Jun 2026', 'Jul 2026', 'Aug 2026', 'Sep 2026', 'Oct 2026', 'Nov 2026', 'Dec 2026']
    planned_curve = [10.0, 18.0, 26.0, 35.0, 44.0, 52.0, 61.0, 70.0, 79.0, 88.0, 95.0, 100.0]
    # Audited progress across timeline (actual achieved up to current month Nov = 51.0%)
    actual_curve = [8.5, 15.0, 22.0, 30.5, 38.0, 42.5, 46.0, 48.0, 49.5, 50.2, float(avg_physical_pct), None]
    spent_curve = [12.0, 21.0, 32.0, 41.0, 48.0, 53.5, 56.0, 57.5, 58.0, 58.4, round((float(total_spent_cr) / float(total_sanctioned_cr) * 100.0), 1) if total_sanctioned_cr else 0.0, None]

    return {
        'total_projects': total_projects,
        'total_sanctioned_cr': float(total_sanctioned_cr),
        'total_spent_cr': float(total_spent_cr),
        'total_released_cr': float(total_released_cr),
        'avg_physical_pct': avg_physical_pct,
        'financial_utilization_pct': round((float(total_spent_cr) / float(total_sanctioned_cr) * 100.0), 1) if total_sanctioned_cr else 0.0,
        'fund_mismatch_count': fund_mismatch_count,
        'delayed_count': delayed_count,
        'blocked_count': blocked_count,
        'on_track_count': on_track_count,
        'completed_count': completed_count,
        'projects_data': projects_data,
        'sector_list': sector_list,
        'zone_list': zone_list,
        'contractor_list': contractor_list,
        'timeline_trend': {
            'months': timeline_months,
            'planned_pct': planned_curve,
            'actual_pct': actual_curve,
            'spent_pct': spent_curve,
        },
    }


def analytics_dashboard_view(request):
    """
    Main Portfolio Visual Analytics & Intelligence Dashboard (/analytics/)
    Features rich grouped charts, financial vs physical variance bars,
    sector capital outlay doughnut, zonal status distribution, S-Curve burnup,
    and prime contractor scorecards.
    """
    analytics_data = _build_portfolio_analytics_data()

    context = {
        'analytics': analytics_data,
        'projects_json': json.dumps(analytics_data['projects_data']),
        'sectors_json': json.dumps(analytics_data['sector_list']),
        'zones_json': json.dumps(analytics_data['zone_list']),
        'contractors_json': json.dumps(analytics_data['contractor_list']),
        'trend_json': json.dumps(analytics_data['timeline_trend']),
        'all_zones': [z[0] for z in AreaProject.ZONE_CHOICES],
        'all_sectors': [s[0] for s in AreaProject.SECTOR_CHOICES],
    }
    return render(request, 'analytics/dashboard.html', context)


@require_GET
def api_portfolio_charts(request):
    """
    JSON API Endpoint for portfolio charts data.
    GET /analytics/api/charts/portfolio/
    """
    analytics_data = _build_portfolio_analytics_data()
    return JsonResponse({'success': True, 'data': analytics_data})


# ------------------------------------------------------------------------------
# 1. Page 4: What-If Delay & Cost Overrun Simulator
# ------------------------------------------------------------------------------

def simulator_view(request):
    """
    Page 4: What-If Delay & Cost Overrun Simulator (/analytics/simulator/)
    Loads project selector, simulation sliders, live escalation models,
    and history of saved stress scenarios.
    """
    projects = AreaProject.objects.all().order_by('title')
    project_id = request.GET.get('project_id')

    selected_project = None
    if project_id:
        selected_project = AreaProject.objects.filter(pk=project_id).first()

    if not selected_project and projects.exists():
        selected_project = projects.first()

    saved_scenarios = []
    if selected_project:
        saved_scenarios = selected_project.simulations.all().order_by('-created_at')

    context = {
        'projects': projects,
        'selected_project': selected_project,
        'saved_scenarios': saved_scenarios,
    }
    return render(request, 'analytics/simulator.html', context)


@require_GET
def api_simulate(request, project_id):
    """
    GET /analytics/api/simulate/<int:project_id>/
    Live recalculation of delay days, cost breakdown, and mitigation directive.
    """
    project = get_object_or_404(AreaProject, pk=project_id)

    try:
        weather_days = max(0, int(request.GET.get('stoppage_days', request.GET.get('weather_days', 0))))
    except (ValueError, TypeError):
        weather_days = 0

    try:
        land_months = max(0.0, float(request.GET.get('land_months', 0.0)))
    except (ValueError, TypeError):
        land_months = 0.0

    try:
        material_inflation = max(-10.0, float(request.GET.get('material_inflation', 0.0)))
    except (ValueError, TypeError):
        material_inflation = 0.0

    try:
        shift_multiplier = float(request.GET.get('shift_multiplier', 1.0))
        if shift_multiplier <= 0:
            shift_multiplier = 1.0
    except (ValueError, TypeError):
        shift_multiplier = 1.0

    sanctioned = float(project.sanctioned_budget_cr)
    spent = float(project.spent_funds_cr)
    remaining_budget = max(0.0, sanctioned - spent)
    base_deadline = project.target_deadline

    # Timeline shock modeling
    raw_delay_days = float(weather_days) + (land_months * 30.4)
    net_delay_days = round(raw_delay_days / shift_multiplier)
    simulated_completion_date = base_deadline + datetime.timedelta(days=int(net_delay_days))

    # Detailed Budget Escalation Components
    material_escalation = remaining_budget * (material_inflation / 100.0)
    shift_overtime = remaining_budget * ((shift_multiplier - 1.0) * 0.15) if shift_multiplier > 1.0 else 0.0
    daily_penalty = float(project.daily_penalty_rate_lakhs)
    delay_holding_cost = (daily_penalty * net_delay_days) / 100.0  # 100 Lakhs = 1 Cr

    cost_overrun_cr = round(material_escalation + shift_overtime + delay_holding_cost, 2)
    revised_budget_cr = round(sanctioned + cost_overrun_cr, 2)

    # Actionable smart mitigation recommendation
    if net_delay_days == 0 and cost_overrun_cr <= 0.0:
        recommendation = "Project metrics remain within baseline envelope. Maintain standard single-shift pace."
    elif net_delay_days > 90:
        recommendation = (
            f"Critical Critical Path Slip ({net_delay_days} days). Mobilize 2.0x Double Shift operations "
            f"and invoke fast-track statutory clearances to curb ₹{delay_holding_cost:.2f} Cr penalty holding accumulation."
        )
    elif cost_overrun_cr > (sanctioned * 0.15):
        overrun_pct = round((cost_overrun_cr / sanctioned) * 100, 1)
        recommendation = (
            f"Severe Capital Escalation: ₹{cost_overrun_cr:.2f} Cr ({overrun_pct}% above sanctioned outlay). "
            f"Impose immediate disbursement freeze on non-critical stages and trigger value engineering audit."
        )
    elif shift_multiplier < 1.5 and net_delay_days > 25:
        recommendation = (
            f"Moderate schedule slip ({net_delay_days} days). Upgrading to 1.5x Extended Shift workforce "
            f"will compress timeline back into target fiscal window."
        )
    else:
        recommendation = (
            f"Manageable operational variance: {net_delay_days} days projected delay with ₹{cost_overrun_cr:.2f} Cr impact. "
            f"Prioritize long-lead procurement to prevent compounding delays."
        )

    return JsonResponse({
        'success': True,
        'project_id': project.id,
        'project_code': project.project_code,
        'base_deadline': base_deadline.isoformat(),
        'simulated_completion_date': simulated_completion_date.isoformat(),
        'net_delay_days': int(net_delay_days),
        'sanctioned_budget_cr': sanctioned,
        'material_escalation_cr': round(material_escalation, 2),
        'shift_overtime_cr': round(shift_overtime, 2),
        'delay_holding_cr': round(delay_holding_cost, 2),
        'cost_overrun_cr': cost_overrun_cr,
        'revised_budget_cr': revised_budget_cr,
        'recommendation': recommendation,
    })


@csrf_exempt
@require_POST
def api_save_scenario(request, project_id):
    """
    POST /analytics/api/simulate/<int:project_id>/save/
    Records a SimulationScenario entry and returns the saved record.
    """
    project = get_object_or_404(AreaProject, pk=project_id)

    data = {}
    if request.body:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST
    else:
        data = request.POST

    scenario_name = str(data.get('scenario_name', '')).strip() or f"Scenario {timezone.now().strftime('%d %b %H:%M')}"
    weather_days = int(data.get('stoppage_days', data.get('weather_days', 0)))
    land_months = Decimal(str(data.get('land_months', '0.0')))
    material_inflation = Decimal(str(data.get('material_inflation', '0.00')))
    shift_multiplier = Decimal(str(data.get('shift_multiplier', '1.0')))
    simulated_delay = int(data.get('simulated_delay_days', 0))
    revised_budget = Decimal(str(data.get('revised_budget_cr', str(project.sanctioned_budget_cr))))

    scenario = SimulationScenario.objects.create(
        project=project,
        scenario_name=scenario_name,
        weather_days=weather_days,
        land_months=land_months,
        material_inflation_pct=material_inflation,
        shift_multiplier=shift_multiplier,
        simulated_delay_days=simulated_delay,
        revised_budget_cr=revised_budget,
    )

    return JsonResponse({
        'success': True,
        'message': f"Scenario '{scenario.scenario_name}' saved successfully.",
        'scenario': {
            'id': scenario.id,
            'scenario_name': scenario.scenario_name,
            'weather_days': scenario.weather_days,
            'land_months': float(scenario.land_months),
            'material_inflation_pct': float(scenario.material_inflation_pct),
            'shift_multiplier': float(scenario.shift_multiplier),
            'simulated_delay_days': scenario.simulated_delay_days,
            'revised_budget_cr': float(scenario.revised_budget_cr),
            'created_at': scenario.created_at.strftime("%b %d, %Y %H:%M"),
        }
    })


# ------------------------------------------------------------------------------
# 2. Page 5: Tranche Release & Fund-Burn Auditor
# ------------------------------------------------------------------------------

def fund_auditor_view(request):
    """
    Page 5: Tranche Release & Fund-Burn Auditor (/analytics/funds/)
    Inspects 4-Tranche release pipelines across projects and enforces
    Public Financial Management System (PFMS) audit compliance.
    """
    projects = AreaProject.objects.select_related('contractor').prefetch_related(
        'tranches'
    ).all().order_by('-start_date')

    context = {
        'projects': projects,
    }
    return render(request, 'analytics/fund_auditor.html', context)


@csrf_exempt
@require_POST
def api_release_tranche(request, tranche_id):
    """
    POST /analytics/api/tranche/<int:tranche_id>/release/
    Validates physical milestone gates and fund mismatch checks:
      - If has_fund_mismatch (spend % - physical % >= 20%), enforces PFMS Audit Lock.
      - If physical % < required_physical_pct, blocks release.
      - If prior tranche is unreleased, blocks release.
      - If eligible, clears tranche and updates project released_funds_cr.
    """
    tranche = get_object_or_404(
        FundTrancheRelease.objects.select_related('project'),
        pk=tranche_id
    )
    project = tranche.project

    if tranche.is_released:
        return JsonResponse({
            'success': False,
            'audit_locked': False,
            'error': f'Tranche {tranche.tranche_number} has already been cleared and released on {tranche.released_on}.'
        }, status=400)

    # 1. Enforce sequence: Prior tranches must be released first
    prior_unreleased = project.tranches.filter(
        tranche_number__lt=tranche.tranche_number,
        is_released=False
    ).exists()
    if prior_unreleased:
        return JsonResponse({
            'success': False,
            'audit_locked': True,
            'error': f'PFMS Sequence Lock: Previous tranche must be cleared before Tranche {tranche.tranche_number} can be released.'
        }, status=400)

    # 2. Enforce Fund Mismatch Audit Lock (Financial Spend % - Physical % >= 20%)
    if project.has_fund_mismatch:
        return JsonResponse({
            'success': False,
            'audit_locked': True,
            'error': (
                f'PFMS Audit Lock: Physical progress ({project.physical_progress_pct}%) lags financial expenditure '
                f'({project.financial_progress_pct}%) by {project.fund_gap_pct}%. An audit hold is enforced under General Financial Rules to prevent fiscal leakage.'
            )
        }, status=400)

    # 3. Enforce Physical Milestone Gate
    if project.physical_progress_pct < tranche.required_physical_pct:
        return JsonResponse({
            'success': False,
            'audit_locked': True,
            'error': (
                f'PFMS Milestone Lock: Verified physical work must reach {tranche.required_physical_pct}% '
                f'before Tranche {tranche.tranche_number} release. Currently verified at {project.physical_progress_pct}%.'
            )
        }, status=400)

    # All checks passed: Release Tranche
    tranche.is_released = True
    tranche.release_status = 'Released'
    tranche.released_on = timezone.localdate()
    tranche.save(update_fields=['is_released', 'release_status', 'released_on'])

    # Increment project's released funds
    project.released_funds_cr += tranche.amount_cr
    project.save(update_fields=['released_funds_cr'])

    return JsonResponse({
        'success': True,
        'tranche_id': tranche.id,
        'tranche_number': tranche.tranche_number,
        'amount_cr': float(tranche.amount_cr),
        'project_id': project.id,
        'released_funds_cr': float(project.released_funds_cr),
        'released_on': tranche.released_on.strftime("%b %d, %Y"),
        'message': f"Tranche {tranche.tranche_number} of ₹{tranche.amount_cr} Cr successfully cleared via PFMS.",
    })


def export_portfolio_csv(request):
    """
    GET /analytics/export/csv/
    Streams a structured CSV audit register of all infrastructure projects:
    Codes, Zones, Sectors, Contractors, Budgets, Physical/Financial Progress,
    Discrepancy Gaps, Blocker Status, Delays, and Penalties.
    """
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="infra_portfolio_audit_{timezone.localdate()}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Project Code',
        'Title',
        'Area Zone',
        'Sector',
        'Contractor',
        'Chief Engineer',
        'Sanctioned Budget (Cr)',
        'Released Funds (Cr)',
        'Spent Funds (Cr)',
        'Physical Progress (%)',
        'Financial Progress (%)',
        'Fund Gap (%)',
        'Fund Mismatch Alert (>=20%)',
        'Project Status',
        'Active Blocker Reason',
        'Target Deadline',
        'Delay Days Past Deadline',
        'Accrued Liquidated Damages (Lakhs)',
    ])

    projects = AreaProject.objects.select_related('contractor').all().order_by('project_code')
    for p in projects:
        writer.writerow([
            p.project_code,
            p.title,
            p.area_zone,
            p.sector,
            p.contractor.name if p.contractor else 'Unassigned',
            p.chief_engineer,
            p.sanctioned_budget_cr,
            p.released_funds_cr,
            p.spent_funds_cr,
            p.physical_progress_pct,
            p.financial_progress_pct,
            p.fund_gap_pct,
            'YES' if p.has_fund_mismatch else 'NO',
            p.status,
            p.active_blocker or 'None (Clear)',
            p.target_deadline.strftime("%Y-%m-%d") if p.target_deadline else 'N/A',
            p.delay_days,
            p.total_penalty_lakhs,
        ])

    return response


# ------------------------------------------------------------------------------
# 3. Unified Audit & Inspection Logs Explorer
# ------------------------------------------------------------------------------

def _collect_unified_logs(selected_project=None, log_type_filter='all'):
    """Helper that compiles and filters logs across all 5 operational categories."""
    inspections_qs = InspectionLog.objects.select_related('project__contractor')
    planned_audits_qs = PlannedAudit.objects.select_related('project__contractor')
    notices_qs = ShowCauseNotice.objects.select_related('project__contractor')
    citizen_qs = CitizenVerification.objects.select_related('project')
    tranches_qs = FundTrancheRelease.objects.select_related('project__contractor')

    if selected_project:
        inspections_qs = inspections_qs.filter(project=selected_project)
        planned_audits_qs = planned_audits_qs.filter(project=selected_project)
        notices_qs = notices_qs.filter(project=selected_project)
        citizen_qs = citizen_qs.filter(project=selected_project)
        tranches_qs = tranches_qs.filter(project=selected_project)

    unified_logs = []

    # 1. Field Inspections
    for item in inspections_qs:
        unified_logs.append({
            'id': f"insp-{item.id}",
            'log_type': 'Field Inspection',
            'type_badge': 'bg-emerald-50 text-emerald-800 border-emerald-200',
            'icon': 'clipboard-check',
            'date': item.inspection_date,
            'timestamp': item.inspection_date.strftime("%b %d, %Y"),
            'project_code': item.project.project_code,
            'project_title': item.project.title,
            'project_id': item.project.id,
            'contractor': item.project.contractor.name if item.project.contractor else 'N/A',
            'actor': item.inspector_name,
            'actor_role': 'Supervising Field Inspector',
            'reference': f"INSP-VERIF-{item.id}",
            'status': item.site_condition_tag,
            'metric': f"{item.physical_pct_recorded}% Physical Verified",
            'remarks': item.remarks or 'Inspection completed under standard engineering audit protocols.',
            'photo_url': item.photo.url if item.photo else None,
        })

    # 2. Planned Audits
    for item in planned_audits_qs:
        unified_logs.append({
            'id': f"audit-{item.id}",
            'log_type': 'Planned Audit Order',
            'type_badge': 'bg-blue-50 text-blue-800 border-blue-200',
            'icon': 'calendar-check',
            'date': item.scheduled_date,
            'timestamp': f"{item.scheduled_date.strftime('%b %d, %Y')} at {item.scheduled_time.strftime('%I:%M %p')}",
            'project_code': item.project.project_code,
            'project_title': item.project.title,
            'project_id': item.project.id,
            'contractor': item.project.contractor.name if item.project.contractor else 'N/A',
            'actor': item.lead_auditor,
            'actor_role': item.auditor_designation,
            'reference': item.notice_code,
            'status': item.status,
            'metric': item.audit_type,
            'remarks': f"Mandatory Attendees: {item.mandatory_attendees}. Required Documents: {item.required_documents}",
            'photo_url': None,
        })

    # 3. Show-Cause Notices
    for item in notices_qs:
        unified_logs.append({
            'id': f"scn-{item.id}",
            'log_type': 'Show-Cause Notice',
            'type_badge': 'bg-rose-50 text-rose-800 border-rose-200',
            'icon': 'file-warning',
            'date': item.issued_date,
            'timestamp': item.issued_date.strftime("%b %d, %Y"),
            'project_code': item.project.project_code,
            'project_title': item.project.title,
            'project_id': item.project.id,
            'contractor': item.contractor.name if item.contractor else 'N/A',
            'actor': item.contractor.name if item.contractor else 'Contractor',
            'actor_role': f"Contractor Reg: {item.contractor.registration_id if item.contractor else 'N/A'}",
            'reference': item.notice_number,
            'status': f"Reply Due: {item.response_deadline.strftime('%b %d, %Y')}",
            'metric': f"₹{item.penalty_lakhs}L Penalty ({item.delay_days_cited} Days Delay)",
            'remarks': item.official_remarks,
            'photo_url': None,
        })

    # 4. Citizen Ground Reports
    for item in citizen_qs:
        unified_logs.append({
            'id': f"cit-{item.id}",
            'log_type': 'Citizen Ground Report',
            'type_badge': 'bg-indigo-50 text-indigo-800 border-indigo-200',
            'icon': 'radio',
            'date': item.created_at.date(),
            'timestamp': item.created_at.strftime("%b %d, %Y %H:%M"),
            'project_code': item.project.project_code,
            'project_title': item.project.title,
            'project_id': item.project.id,
            'contractor': item.project.contractor.name if item.project.contractor else 'N/A',
            'actor': item.citizen_name,
            'actor_role': f"Ward Resident ({item.locality})",
            'reference': f"CIT-VERIF-{item.id}",
            'status': item.observation_status,
            'metric': item.observation_status,
            'remarks': item.comment or 'Ground-truth site observation logged without notes.',
            'photo_url': None,
        })

    # 5. PFMS Capital Tranche Releases
    for item in tranches_qs:
        log_date = item.released_on if item.released_on else item.project.start_date
        unified_logs.append({
            'id': f"trn-{item.id}",
            'log_type': 'Fund Tranche Release',
            'type_badge': 'bg-emerald-50 text-emerald-800 border-emerald-200' if item.is_released else 'bg-slate-100 text-slate-700 border-slate-200',
            'icon': 'banknote',
            'date': log_date,
            'timestamp': item.released_on.strftime("%b %d, %Y") if item.released_on else "Pending Clearance",
            'project_code': item.project.project_code,
            'project_title': item.project.title,
            'project_id': item.project.id,
            'contractor': item.project.contractor.name if item.project.contractor else 'N/A',
            'actor': 'PFMS Disbursement Directorate',
            'actor_role': 'Capital Grant Authority',
            'reference': f"PFMS-TRN-{item.project.project_code}-0{item.tranche_number}",
            'status': item.release_status,
            'metric': f"₹{item.amount_cr} Cr (Gate: {item.required_physical_pct}% Physical)",
            'remarks': f"Physical gate threshold: {item.required_physical_pct}% verified work required before clearance.",
            'photo_url': None,
        })

    # Sort descending
    unified_logs.sort(key=lambda x: x['date'], reverse=True)

    counts = {
        'total': len(unified_logs),
        'inspections': inspections_qs.count(),
        'audits': planned_audits_qs.count(),
        'notices': notices_qs.count(),
        'citizen': citizen_qs.count(),
        'tranches': tranches_qs.count(),
    }

    # Filter by log_type if requested
    if log_type_filter and log_type_filter != 'all':
        type_mapping = {
            'inspection': 'Field Inspection',
            'audit': 'Planned Audit Order',
            'notice': 'Show-Cause Notice',
            'citizen': 'Citizen Ground Report',
            'tranche': 'Fund Tranche Release',
        }
        target_name = type_mapping.get(log_type_filter.lower())
        if target_name:
            unified_logs = [l for l in unified_logs if l['log_type'] == target_name]

    return unified_logs, counts


def logs_explorer_view(request):
    """
    Unified Audit & Inspection Logs Explorer (/analytics/logs/)
    Interactive on-screen viewer with project dropdown selector and category filtering.
    """
    projects = AreaProject.objects.select_related('contractor').all().order_by('title')
    project_param = request.GET.get('project', 'all')
    log_type_filter = request.GET.get('type', 'all')

    selected_project = None
    if project_param and project_param != 'all':
        selected_project = AreaProject.objects.filter(
            models.Q(id__iexact=project_param) | models.Q(project_code__iexact=project_param)
        ).first()

    unified_logs, counts = _collect_unified_logs(selected_project, log_type_filter)

    context = {
        'projects': projects,
        'selected_project': selected_project,
        'selected_project_id': selected_project.id if selected_project else 'all',
        'selected_log_type': log_type_filter,
        'unified_logs': unified_logs,
        'counts': counts,
    }
    return render(request, 'analytics/logs_explorer.html', context)


def export_logs_csv(request):
    """
    GET /analytics/logs/export/csv/
    Streams CSV containing filtered logs for the selected project and log type.
    """
    project_param = request.GET.get('project', 'all')
    log_type_filter = request.GET.get('type', 'all')

    selected_project = None
    if project_param and project_param != 'all':
        selected_project = AreaProject.objects.filter(
            models.Q(id__iexact=project_param) | models.Q(project_code__iexact=project_param)
        ).first()

    unified_logs, _ = _collect_unified_logs(selected_project, log_type_filter)

    proj_tag = selected_project.project_code if selected_project else "all_projects"
    type_tag = log_type_filter if log_type_filter else "all_types"
    filename = f"infra_audit_logs_{proj_tag}_{type_tag}_{timezone.localdate()}.csv"

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        'Log Type',
        'Reference Code',
        'Date / Timestamp',
        'Project Code',
        'Project Title',
        'Contractor',
        'Actor / Officer / Reporter',
        'Role / Designation',
        'Status / Category',
        'Key Metric / Valuation',
        'Detailed Notes / Technical Remarks',
    ])

    for log in unified_logs:
        writer.writerow([
            log['log_type'],
            log['reference'],
            log['timestamp'],
            log['project_code'],
            log['project_title'],
            log['contractor'],
            log['actor'],
            log['actor_role'],
            log['status'],
            log['metric'],
            log['remarks'],
        ])

    return response
