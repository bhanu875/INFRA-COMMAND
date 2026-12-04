import datetime
import json
from decimal import Decimal
from django.contrib import messages
from django.db.models import Avg, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from analytics.models import FundTrancheRelease
from governance.models import Contractor, CitizenVerification
from .forms import AreaProjectForm, InspectionLogForm
from .models import AreaProject, InspectionLog, MilestoneStage, SubTask, PlannedAudit


# ------------------------------------------------------------------------------
# 1. Global Metrics Shared Helper
# ------------------------------------------------------------------------------

def get_global_metrics():
    """
    Computes jurisdiction-wide infrastructure metrics for the top header ribbon:
      - total active projects (status != 'Completed')
      - total projects
      - total sanctioned budget (₹ Cr)
      - total spent funds (₹ Cr)
      - average physical completion %
      - count of projects with fund mismatch (financial % - physical % >= 20)
      - count of blocked projects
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

    return {
        'total_active_projects': active_projects.count(),
        'total_projects': all_projects.count(),
        'total_sanctioned_budget_cr': round(float(total_sanctioned), 2),
        'total_spent_cr': round(float(total_spent), 2),
        'avg_physical_completion_pct': round(float(avg_physical), 2),
        'fund_mismatch_count': mismatch_count,
        'blocked_projects_count': blocked_count,
    }


# ------------------------------------------------------------------------------
# 2. Main Page Views (App 1: Monitor)
# ------------------------------------------------------------------------------

def explorer_view(request):
    """
    Project Explorer (/):
    Filters projects by zone, sector, status (including special 'Fund Mismatch' filter),
    and keyword search q.
    """
    projects = AreaProject.objects.select_related('contractor').all()

    zone = request.GET.get('zone', '').strip()
    sector = request.GET.get('sector', '').strip()
    status = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()

    if zone and zone != 'All':
        projects = projects.filter(area_zone=zone)

    if sector and sector != 'All':
        projects = projects.filter(sector=sector)

    if status and status != 'All':
        if status.lower() in ['mismatch', 'fund mismatch']:
            project_ids = [p.id for p in projects if p.has_fund_mismatch]
            projects = projects.filter(id__in=project_ids)
        else:
            projects = projects.filter(status=status)

    if q:
        projects = projects.filter(
            Q(title__icontains=q) |
            Q(project_code__icontains=q) |
            Q(chief_engineer__icontains=q) |
            Q(location_landmark__icontains=q) |
            Q(contractor__name__icontains=q)
        )

    context = {
        'projects': projects,
        'global_metrics': get_global_metrics(),
        'zone_choices': [c[0] for c in AreaProject.ZONE_CHOICES],
        'sector_choices': [c[0] for c in AreaProject.SECTOR_CHOICES],
        'status_choices': [c[0] for c in AreaProject.STATUS_CHOICES] + ['Fund Mismatch'],
        'selected_zone': zone,
        'selected_sector': sector,
        'selected_status': status,
        'search_query': q,
    }
    return render(request, 'monitor/explorer.html', context)


def dossier_view(request, pk):
    """
    Project Dossier (/project/<int:pk>/):
    Loads single project master details, 5 ordered MilestoneStage records
    with nested SubTask items, InspectionLog history, and CitizenVerification reports.
    """
    project = get_object_or_404(
        AreaProject.objects.select_related('contractor'),
        pk=pk
    )
    milestones = project.milestones.prefetch_related('subtasks').order_by('stage_order')
    inspections = project.inspections.order_by('-inspection_date')
    citizen_verifications = project.citizen_verifications.order_by('-created_at')
    planned_audits = project.planned_audits.order_by('-scheduled_date', '-scheduled_time')
    builder_dprs = project.builder_dprs.select_related('submitted_by', 'milestone_stage').order_by('-report_date', '-created_at')

    verified_dprs = project.builder_dprs.filter(verification_status='Verified by Engineer').order_by('report_date')
    dpr_chart_labels = [d.report_date.strftime('%b %d') for d in verified_dprs]
    dpr_chart_increments = [float(d.progress_increment_pct) for d in verified_dprs]
    dpr_chart_manpower = [d.total_manpower for d in verified_dprs]

    context = {
        'project': project,
        'milestones': milestones,
        'inspections': inspections,
        'citizen_verifications': citizen_verifications,
        'planned_audits': planned_audits,
        'builder_dprs': builder_dprs,
        'global_metrics': get_global_metrics(),
        'dpr_chart_json': json.dumps({
            'labels': dpr_chart_labels,
            'increments': dpr_chart_increments,
            'manpower': dpr_chart_manpower,
        }),
    }
    return render(request, 'monitor/dossier.html', context)


def manage_entry_view(request):
    """
    Quick Launchpad & Field Inspection Log (/manage/):
    2-Tab form handling:
      (a) Launching a new AreaProject and automatically generating its 5 default
          MilestoneStage records, starter SubTasks, and 4 FundTrancheRelease records.
      (b) Logging a new InspectionLog that updates the project's physical_progress_pct.
    """
    DEFAULT_STAGES = [
        {
            "order": 1,
            "title": "Stage 1: Feasibility, Environmental Clearances & Site Survey",
            "subtasks": [
                "Topographical & Geotechnical Soil Investigation",
                "Statutory Right-of-Way & Environmental Clearances",
                "Initial Contractor Mobilization & Boundary Security",
            ],
        },
        {
            "order": 2,
            "title": "Stage 2: Foundation, Substructure & Earthworks",
            "subtasks": [
                "Excavation & Sub-surface Soil Stabilization",
                "Deep Foundation Piling & Raft Reinforcement",
                "Substructure Inspection & Concrete Cube Testing",
            ],
        },
        {
            "order": 3,
            "title": "Stage 3: Core Superstructure & Main Utility Corridors",
            "subtasks": [
                "Erection of Main Structural Framework / Conduits",
                "Primary Utility Piping, Cable Trays & Encasement",
                "Mid-stage Structural Alignment & Safety Compliance",
            ],
        },
        {
            "order": 4,
            "title": "Stage 4: Systems Installation, Telemetry & Fit-Out",
            "subtasks": [
                "Mechanical, Electrical & Specialized System Fit-Out",
                "SCADA Telemetry, Sensor Grid & Power Tie-In",
                "Subsystem Pre-commissioning & Diagnostic Trials",
            ],
        },
        {
            "order": 5,
            "title": "Stage 5: Quality Audits, Load Testing & Commissioning",
            "subtasks": [
                "Integrated Third-Party Quality Audit",
                "Full-Load Stress Test & Calibration Run",
                "Statutory Completion Certification & Municipal Handover",
            ],
        },
    ]

    initial_insp = {'inspection_date': timezone.localdate()}
    preset_project_id = request.GET.get('project')
    if preset_project_id:
        try:
            initial_insp['project'] = int(preset_project_id)
        except ValueError:
            pass

    project_form = AreaProjectForm(prefix='proj')
    inspection_form = InspectionLogForm(initial=initial_insp, prefix='insp')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create_project':
            project_form = AreaProjectForm(request.POST, prefix='proj')
            if project_form.is_valid():
                project = project_form.save(commit=False)
                project.physical_progress_pct = Decimal('0.00')
                project.save()

                # 1. Generate 5 default milestone stages with starter subtasks
                for s_data in DEFAULT_STAGES:
                    stage = MilestoneStage.objects.create(
                        project=project,
                        stage_order=s_data['order'],
                        title=s_data['title'],
                        progress_pct=Decimal('0.00'),
                        is_blocked=False,
                    )
                    for sub_title in s_data['subtasks']:
                        SubTask.objects.create(
                            milestone=stage,
                            title=sub_title,
                            estimated_days=15,
                            is_completed=False,
                        )

                # 2. Automatically generate 4 FundTrancheRelease records
                sanctioned = project.sanctioned_budget_cr
                tranche_specs = [
                    (1, round(sanctioned * Decimal('0.25'), 2), Decimal('0.00'), True, 'Released', timezone.localdate()),
                    (2, round(sanctioned * Decimal('0.30'), 2), Decimal('30.00'), False, 'Pending Milestone', None),
                    (3, round(sanctioned * Decimal('0.25'), 2), Decimal('65.00'), False, 'Pending Milestone', None),
                    (4, round(sanctioned * Decimal('0.20'), 2), Decimal('100.00'), False, 'Pending Milestone', None),
                ]
                for t_num, t_amt, t_req_pct, t_rel, t_status, t_date in tranche_specs:
                    FundTrancheRelease.objects.create(
                        project=project,
                        tranche_number=t_num,
                        amount_cr=t_amt,
                        required_physical_pct=t_req_pct,
                        is_released=t_rel,
                        release_status=t_status,
                        released_on=t_date,
                    )

                project.recalculate_progress(save=True)
                messages.success(
                    request,
                    f"Project [{project.project_code}] '{project.title}' launched with 5 milestones and 4 fund tranches."
                )
                return redirect('monitor:dossier', pk=project.pk)

        elif action == 'create_inspection':
            inspection_form = InspectionLogForm(request.POST, request.FILES, prefix='insp')
            if inspection_form.is_valid():
                inspection = inspection_form.save()

                # Update the project's physical_progress_pct
                project = inspection.project
                project.physical_progress_pct = inspection.physical_pct_recorded

                # Synchronize status
                if project.physical_progress_pct >= Decimal('100.00'):
                    project.status = 'Completed'
                elif project.status == 'Completed' and project.physical_progress_pct < Decimal('100.00'):
                    today = timezone.localdate()
                    if project.target_deadline and today > project.target_deadline:
                        project.status = 'Delayed'
                    else:
                        project.status = 'On Track'

                project.save(update_fields=['physical_progress_pct', 'status'])
                messages.success(
                    request,
                    f"Inspection logged for [{project.project_code}]. Physical completion updated to {inspection.physical_pct_recorded}%."
                )
                return redirect('monitor:dossier', pk=project.pk)

        elif action == 'plan_audit':
            project_id = request.POST.get('audit_project_id')
            project = get_object_or_404(AreaProject, pk=project_id)
            audit_type = request.POST.get('audit_type', 'Statutory Milestone Verification')
            scheduled_date_raw = request.POST.get('scheduled_date')
            scheduled_time_raw = request.POST.get('scheduled_time', '10:00')
            lead_auditor = request.POST.get('lead_auditor', '').strip() or 'Er. V. R. Deshmukh'
            auditor_designation = request.POST.get('auditor_designation', '').strip() or 'Superintending Engineer (Vigilance & Quality)'
            mandatory_attendees = request.POST.get('mandatory_attendees', '').strip() or 'Project Director, Quality Control In-Charge, Resident Site Engineer'
            required_documents = request.POST.get('required_documents', '').strip() or 'Measurement Book (MB), Concrete Cube Test Slips, Steel Mill Test Reports, Labor Muster Rolls'
            special_instructions = request.POST.get('special_instructions', '').strip()

            try:
                scheduled_date = datetime.datetime.strptime(scheduled_date_raw, '%Y-%m-%d').date()
            except (ValueError, TypeError):
                scheduled_date = timezone.localdate() + datetime.timedelta(days=3)

            try:
                scheduled_time = datetime.datetime.strptime(scheduled_time_raw, '%H:%M').time()
            except (ValueError, TypeError):
                scheduled_time = datetime.time(10, 0)

            timestamp_suffix = int(timezone.now().timestamp()) % 100000
            notice_code = f"AUD-2026-{project.project_code}-{timestamp_suffix}"

            audit = PlannedAudit.objects.create(
                notice_code=notice_code,
                project=project,
                audit_type=audit_type,
                scheduled_date=scheduled_date,
                scheduled_time=scheduled_time,
                lead_auditor=lead_auditor,
                auditor_designation=auditor_designation,
                mandatory_attendees=mandatory_attendees,
                required_documents=required_documents,
                special_instructions=special_instructions,
                status='Scheduled',
            )

            messages.success(
                request,
                f"Statutory Audit Notice [{audit.notice_code}] scheduled for {project.title} on {audit.scheduled_date.strftime('%b %d, %Y')}."
            )
            return redirect('monitor:dossier', pk=project.pk)

    context = {
        'project_form': project_form,
        'inspection_form': inspection_form,
        'projects': AreaProject.objects.all().order_by('title'),
        'contractors': Contractor.objects.all().order_by('name'),
        'audit_type_choices': [c[0] for c in PlannedAudit.AUDIT_TYPE_CHOICES],
        'preset_tab': request.GET.get('tab', 'project'),
        'preset_project_id': preset_project_id,
        'global_metrics': get_global_metrics(),
    }
    return render(request, 'monitor/manage_entry.html', context)


# ------------------------------------------------------------------------------
# 3. JSON API Endpoints for Live UI Interactivity
# ------------------------------------------------------------------------------

@csrf_exempt
@require_POST
def api_subtask_toggle(request, task_id):
    """
    POST /api/subtask/<int:task_id>/toggle/
    Toggles is_completed, recalculates stage and project progress %,
    and returns updated percentages and status as JSON.
    """
    task = get_object_or_404(SubTask.objects.select_related('milestone__project'), pk=task_id)

    task.is_completed = not task.is_completed
    task.save(update_fields=['is_completed'])

    milestone = task.milestone
    stage_progress = milestone.recalculate_stage(save=True)

    project = milestone.project
    project_progress = project.recalculate_progress(save=True)

    today = timezone.localdate()
    if not project.milestones.filter(is_blocked=True).exists():
        if project.physical_progress_pct >= Decimal('100.00'):
            project.status = 'Completed'
        elif project.target_deadline and today > project.target_deadline:
            project.status = 'Delayed'
        else:
            project.status = 'On Track'
        project.save(update_fields=['status'])

    return JsonResponse({
        'success': True,
        'task_id': task.id,
        'is_completed': task.is_completed,
        'stage_id': milestone.id,
        'stage_progress_pct': float(stage_progress),
        'project_id': project.id,
        'project_progress_pct': float(project_progress),
        'project_status': project.status,
        'fund_gap_pct': project.fund_gap_pct,
        'has_fund_mismatch': project.has_fund_mismatch,
    })


@csrf_exempt
@require_POST
def api_milestone_blocker(request, stage_id):
    """
    POST /api/milestone/<int:stage_id>/blocker/
    Toggles is_blocked and saves blocker_reason, updates project status,
    and returns JSON.
    """
    stage = get_object_or_404(MilestoneStage.objects.select_related('project'), pk=stage_id)

    data = {}
    if request.body:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST
    else:
        data = request.POST

    if 'is_blocked' in data:
        raw_val = data.get('is_blocked')
        if isinstance(raw_val, str):
            stage.is_blocked = raw_val.lower() in ['true', '1', 'yes']
        else:
            stage.is_blocked = bool(raw_val)
    else:
        stage.is_blocked = not stage.is_blocked

    if 'blocker_reason' in data:
        stage.blocker_reason = str(data.get('blocker_reason', '')).strip()

    stage.save(update_fields=['is_blocked', 'blocker_reason'])

    project = stage.project
    today = timezone.localdate()

    if project.milestones.filter(is_blocked=True).exists():
        project.status = 'Blocked'
    else:
        if project.physical_progress_pct >= Decimal('100.00'):
            project.status = 'Completed'
        elif project.target_deadline and today > project.target_deadline:
            project.status = 'Delayed'
        else:
            project.status = 'On Track'

    project.save(update_fields=['status'])

    return JsonResponse({
        'success': True,
        'stage_id': stage.id,
        'is_blocked': stage.is_blocked,
        'blocker_reason': stage.blocker_reason,
        'project_id': project.id,
        'project_status': project.status,
    })


@csrf_exempt
@require_POST
def api_dispatch_audit_notice(request, audit_id):
    """
    POST /api/audit/<int:audit_id>/dispatch/
    Marks the audit notice as dispatched and returns JSON notice payload
    for on-screen viewing and printable order generation.
    """
    audit = get_object_or_404(
        PlannedAudit.objects.select_related('project__contractor'),
        pk=audit_id
    )
    audit.status = 'Notice Dispatched'
    audit.dispatched_at = timezone.now()
    audit.save(update_fields=['status', 'dispatched_at'])

    project = audit.project
    contractor = project.contractor

    return JsonResponse({
        'success': True,
        'message': f"Official Audit Order [{audit.notice_code}] dispatched to {contractor.name}.",
        'audit': {
            'id': audit.id,
            'notice_code': audit.notice_code,
            'project_code': project.project_code,
            'project_title': project.title,
            'area_zone': project.area_zone,
            'sector': project.sector,
            'location_landmark': project.location_landmark,
            'chief_engineer': project.chief_engineer,
            'contractor_name': contractor.name,
            'contractor_reg': contractor.registration_id,
            'contact_person': contractor.contact_person,
            'contractor_email': contractor.email,
            'contractor_phone': contractor.phone,
            'audit_type': audit.audit_type,
            'scheduled_date': audit.scheduled_date.strftime("%B %d, %Y"),
            'scheduled_time': audit.scheduled_time.strftime("%I:%M %p"),
            'lead_auditor': audit.lead_auditor,
            'auditor_designation': audit.auditor_designation,
            'mandatory_attendees': audit.mandatory_attendees,
            'required_documents': audit.required_documents,
            'special_instructions': audit.special_instructions,
            'status': audit.status,
            'dispatched_at': audit.dispatched_at.strftime("%B %d, %Y at %I:%M %p"),
        }
    })


@csrf_exempt
@require_POST
def api_resolve_blocker(request, stage_id):
    """
    POST /api/milestone/<int:stage_id>/resolve-blocker/
    Quick-resolves an active blocker on a milestone stage,
    logs the resolution note, restores project status, and returns JSON.
    """
    stage = get_object_or_404(MilestoneStage.objects.select_related('project'), pk=stage_id)

    data = {}
    if request.body:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST
    else:
        data = request.POST

    resolution_note = str(data.get('resolution_note', 'Statutory/Site clearance resolved by project authority.')).strip()

    stage.is_blocked = False
    stage.blocker_reason = f"[RESOLVED {timezone.localdate().strftime('%b %d, %Y')}]: {resolution_note}"
    stage.save(update_fields=['is_blocked', 'blocker_reason'])

    project = stage.project
    today = timezone.localdate()

    if project.milestones.filter(is_blocked=True).exists():
        project.status = 'Blocked'
    else:
        if project.physical_progress_pct >= Decimal('100.00'):
            project.status = 'Completed'
        elif project.target_deadline and today > project.target_deadline:
            project.status = 'Delayed'
        else:
            project.status = 'On Track'

    project.save(update_fields=['status'])

    return JsonResponse({
        'success': True,
        'message': f"Blocker on Stage {stage.stage_order} resolved successfully.",
        'stage_id': stage.id,
        'is_blocked': False,
        'blocker_reason': stage.blocker_reason,
        'project_id': project.id,
        'project_status': project.status,
    })


# Compatibility view for Simulator if accessed directly through monitor
def simulator_view(request):
    """Forward to simulator template if navigated within App 1 context."""
    projects = AreaProject.objects.all().order_by('title')
    project_id = request.GET.get('project_id')
    selected_project = None
    if project_id:
        selected_project = AreaProject.objects.filter(pk=project_id).first()
    if not selected_project and projects.exists():
        selected_project = projects.first()

    return render(request, 'monitor/simulator.html', {
        'projects': projects,
        'selected_project': selected_project,
        'global_metrics': get_global_metrics(),
    })


# Compatibility view for Contractors if accessed directly through monitor
def contractors_view(request):
    """Forward to contractors template if navigated within App 1 context."""
    contractors = Contractor.objects.prefetch_related('projects').all()
    show_cause_projects = AreaProject.objects.filter(
        status__in=['Delayed', 'Blocked']
    ).select_related('contractor').order_by('contractor__name', '-start_date')

    return render(request, 'monitor/contractors.html', {
        'contractors': contractors,
        'show_cause_projects': show_cause_projects,
        'global_metrics': get_global_metrics(),
    })


@require_GET
def api_simulate(request, project_id):
    """Compatibility API for simulator."""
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
        material_inflation = max(0.0, float(request.GET.get('material_inflation', 0.0)))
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

    raw_delay_days = float(weather_days) + (land_months * 30.4)
    net_delay_days = round(raw_delay_days / shift_multiplier)
    simulated_completion_date = base_deadline + datetime.timedelta(days=int(net_delay_days))

    inflation_cost = remaining_budget * (material_inflation / 100.0)
    shift_premium = remaining_budget * ((shift_multiplier - 1.0) * 0.15) if shift_multiplier > 1.0 else 0.0
    daily_penalty = float(project.daily_penalty_rate_lakhs)
    penalty_cost_cr = (daily_penalty * net_delay_days) / 100.0

    cost_overrun_cr = round(inflation_cost + shift_premium + penalty_cost_cr, 2)
    revised_budget_cr = round(sanctioned + cost_overrun_cr, 2)

    if net_delay_days == 0 and cost_overrun_cr == 0.0:
        recommendation = "Project parameters remain nominal. Maintain baseline milestone velocity."
    elif net_delay_days > 90:
        recommendation = f"Critical schedule slip ({net_delay_days} days). Recommend 2.0x shift speed and fast-track clearances."
    elif cost_overrun_cr > (sanctioned * 0.15):
        recommendation = f"Severe financial escalation: ₹{cost_overrun_cr:.2f} Cr overrun. Impose non-critical expenditure freeze."
    else:
        recommendation = f"Manageable operational variance: {net_delay_days} days slip with ₹{cost_overrun_cr:.2f} Cr projected overrun."

    return JsonResponse({
        'success': True,
        'project_id': project.id,
        'project_code': project.project_code,
        'base_deadline': base_deadline.isoformat(),
        'simulated_completion_date': simulated_completion_date.isoformat(),
        'net_delay_days': int(net_delay_days),
        'sanctioned_budget_cr': sanctioned,
        'revised_budget_cr': revised_budget_cr,
        'cost_overrun_cr': cost_overrun_cr,
        'penalty_cost_cr': round(penalty_cost_cr, 2),
        'recommendation': recommendation,
    })
