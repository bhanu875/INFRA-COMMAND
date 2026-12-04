from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from governance.models import Contractor, ShowCauseNotice
from monitor.models import AreaProject, MilestoneStage, PlannedAudit
from .forms import BuilderLoginForm, DailyProgressReportForm, NoticeResponseForm
from .models import BuilderProfile, DailyProgressReport, NoticeResponse


def get_contractor_for_user(user):
    """
    Retrieves the Contractor company associated with the logged-in user.
    Supports builder profile lookup with fallback for staff/superuser.
    """
    if not user.is_authenticated:
        return None
    if hasattr(user, 'builder_profile'):
        return user.builder_profile.contractor
    profile = BuilderProfile.objects.filter(user=user).select_related('contractor').first()
    if profile:
        return profile.contractor
    if user.is_staff or user.is_superuser:
        return Contractor.objects.first()
    return None


# ------------------------------------------------------------------------------
# 1. Authentication Views
# ------------------------------------------------------------------------------

def builder_login_view(request):
    """
    Dedicated Contractor Portal Login.
    Includes quick demo-access credentials for each prequalified contractor.
    """
    if request.user.is_authenticated:
        c = get_contractor_for_user(request.user)
        if c:
            return redirect('builder:dashboard')

    form = BuilderLoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            contractor = get_contractor_for_user(user)
            if contractor:
                messages.success(request, f"Welcome back, {user.get_full_name() or user.username} ({contractor.name})")
            else:
                messages.info(request, f"Logged in as {user.username}")
            next_url = request.GET.get('next') or 'builder:dashboard'
            return redirect(next_url)
        else:
            messages.error(request, "Invalid contractor portal credentials. Please verify username and password.")

    context = {
        'form': form,
    }
    return render(request, 'builder/login.html', context)


def builder_logout_view(request):
    """Logs out the builder and returns to builder login page."""
    logout(request)
    messages.info(request, "You have been successfully logged out of the Builder Portal.")
    return redirect('builder:login')


# ------------------------------------------------------------------------------
# 2. Builder Workspace & Dashboard
# ------------------------------------------------------------------------------

@login_required(login_url='builder:login')
def builder_dashboard_view(request):
    """
    Builder Workspace Dashboard.
    Strictly scoped to the logged-in contractor company:
      - Assigned projects with live milestone stages and progress.
      - Today's EOD Daily Progress Report (DPR) filing status.
      - Active statutory show-cause notices & planned audit radar.
      - Recent daily work logs history.
    """
    contractor = get_contractor_for_user(request.user)
    if not contractor:
        messages.error(request, "Your user account is not linked to any registered contractor profile.")
        return redirect('builder:login')

    today = timezone.now().date()
    my_projects = AreaProject.objects.filter(contractor=contractor).order_by('-start_date')
    my_dprs = DailyProgressReport.objects.filter(contractor=contractor).select_related('project', 'milestone_stage').order_by('-report_date', '-created_at')
    recent_dprs = my_dprs[:8]

    # Today's DPR check
    today_dpr = DailyProgressReport.objects.filter(contractor=contractor, report_date=today).first()

    # Notices & Audits for this contractor
    my_notices = ShowCauseNotice.objects.filter(contractor=contractor).select_related('project').order_by('-issued_date')
    unresolved_notices = my_notices.filter(builder_responses__isnull=True)

    my_audits = PlannedAudit.objects.filter(project__contractor=contractor).select_related('project').order_by('scheduled_date')
    upcoming_audits = my_audits.filter(status='Scheduled', scheduled_date__gte=today)

    # Aggregated metrics for builder's portfolio
    total_projects = my_projects.count()
    total_outlay = sum(p.sanctioned_budget_cr for p in my_projects) if total_projects else Decimal('0.00')
    total_spent = sum(p.spent_funds_cr for p in my_projects) if total_projects else Decimal('0.00')
    avg_physical_pct = round(sum(p.physical_progress_pct for p in my_projects) / total_projects, 1) if total_projects else 0.0

    # Total manpower logged today
    today_skilled = sum(d.skilled_workers for d in my_dprs.filter(report_date=today))
    today_unskilled = sum(d.unskilled_workers for d in my_dprs.filter(report_date=today))
    today_total_manpower = today_skilled + today_unskilled

    context = {
        'contractor': contractor,
        'projects': my_projects,
        'recent_dprs': recent_dprs,
        'today_dpr': today_dpr,
        'today': today,
        'total_projects': total_projects,
        'total_outlay': total_outlay,
        'total_spent': total_spent,
        'avg_physical_pct': avg_physical_pct,
        'today_total_manpower': today_total_manpower,
        'today_skilled': today_skilled,
        'today_unskilled': today_unskilled,
        'unresolved_notices': unresolved_notices,
        'upcoming_audits': upcoming_audits,
    }
    return render(request, 'builder/dashboard.html', context)


@login_required(login_url='builder:login')
def builder_project_detail_view(request, pk):
    """
    Builder's view of an assigned project.
    Shows the 5 milestone stages, subtasks, tranches, and past DPR logs.
    """
    contractor = get_contractor_for_user(request.user)
    project = get_object_or_404(AreaProject.objects.prefetch_related('milestones__subtasks', 'tranches'), pk=pk, contractor=contractor)

    dprs = DailyProgressReport.objects.filter(project=project).order_by('-report_date')
    notices = ShowCauseNotice.objects.filter(project=project).order_by('-issued_date')
    audits = PlannedAudit.objects.filter(project=project).order_by('-scheduled_date')

    context = {
        'contractor': contractor,
        'project': project,
        'milestones': project.milestones.all().order_by('stage_order'),
        'tranches': project.tranches.all().order_by('tranche_number'),
        'dprs': dprs,
        'notices': notices,
        'audits': audits,
    }
    return render(request, 'builder/project_detail.html', context)


# ------------------------------------------------------------------------------
# 3. Daily Progress Reports (EOD Work Logs)
# ------------------------------------------------------------------------------

@login_required(login_url='builder:login')
def builder_dpr_create_view(request):
    """
    Filing of the End-of-Day (EOD) Daily Progress Report.
    """
    contractor = get_contractor_for_user(request.user)
    if not contractor:
        return redirect('builder:login')

    initial_project_id = request.GET.get('project')
    initial_data = {}
    if initial_project_id:
        proj = AreaProject.objects.filter(pk=initial_project_id, contractor=contractor).first()
        if proj:
            initial_data['project'] = proj.id

    if request.method == 'POST':
        form = DailyProgressReportForm(request.POST, request.FILES, contractor=contractor)
        if form.is_valid():
            dpr = form.save(commit=False)
            dpr.contractor = contractor
            dpr.submitted_by = request.user
            dpr.save()

            messages.success(
                request,
                f"EOD Daily Progress Report successfully recorded for {dpr.project.project_code} ({dpr.report_date})."
            )
            return redirect('builder:dashboard')
    else:
        form = DailyProgressReportForm(initial=initial_data, contractor=contractor)

    context = {
        'contractor': contractor,
        'form': form,
    }
    return render(request, 'builder/dpr_form.html', context)


@login_required(login_url='builder:login')
def builder_dpr_list_view(request):
    """
    Historical ledger of all End-of-Day Daily Progress Reports filed by this contractor.
    """
    contractor = get_contractor_for_user(request.user)
    if not contractor:
        return redirect('builder:login')

    dprs = DailyProgressReport.objects.filter(contractor=contractor).select_related('project', 'milestone_stage').order_by('-report_date', '-created_at')

    # Optional filter by project
    project_id = request.GET.get('project')
    selected_project = None
    if project_id:
        selected_project = AreaProject.objects.filter(pk=project_id, contractor=contractor).first()
        if selected_project:
            dprs = dprs.filter(project=selected_project)

    context = {
        'contractor': contractor,
        'dprs': dprs,
        'my_projects': AreaProject.objects.filter(contractor=contractor),
        'selected_project': selected_project,
    }
    return render(request, 'builder/dpr_list.html', context)


@login_required(login_url='builder:login')
def builder_dpr_detail_view(request, pk):
    """Detailed view of an individual EOD report."""
    contractor = get_contractor_for_user(request.user)
    dpr = get_object_or_404(DailyProgressReport.objects.select_related('project', 'milestone_stage', 'submitted_by'), pk=pk, contractor=contractor)

    context = {
        'contractor': contractor,
        'dpr': dpr,
    }
    return render(request, 'builder/dpr_detail.html', context)


# ------------------------------------------------------------------------------
# 4. Statutory Notices & Audits Inbox
# ------------------------------------------------------------------------------

@login_required(login_url='builder:login')
def builder_notices_view(request):
    """
    Contractor legal inbox: Planned Audits & 15-Day Show-Cause Notices.
    """
    contractor = get_contractor_for_user(request.user)
    if not contractor:
        return redirect('builder:login')

    notices = ShowCauseNotice.objects.filter(contractor=contractor).select_related('project').prefetch_related('builder_responses').order_by('-issued_date')
    audits = PlannedAudit.objects.filter(project__contractor=contractor).select_related('project').order_by('scheduled_date')

    context = {
        'contractor': contractor,
        'notices': notices,
        'audits': audits,
    }
    return render(request, 'builder/notices.html', context)


@login_required(login_url='builder:login')
def builder_respond_notice_view(request, notice_id):
    """
    Formal legal reply by builder to a 15-day show-cause notice.
    """
    contractor = get_contractor_for_user(request.user)
    notice = get_object_or_404(ShowCauseNotice.objects.select_related('project'), pk=notice_id, contractor=contractor)

    form = NoticeResponseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        resp = form.save(commit=False)
        resp.notice = notice
        resp.contractor = contractor
        resp.submitted_by = request.user
        resp.save()

        messages.success(request, f"Official response to Docket {notice.notice_number} submitted successfully.")
        return redirect('builder:notices')

    context = {
        'contractor': contractor,
        'notice': notice,
        'form': form,
    }
    return render(request, 'builder/notice_respond.html', context)


# ------------------------------------------------------------------------------
# 5. Chief Engineer / Project Head Review API
# ------------------------------------------------------------------------------

@csrf_exempt
@require_POST
def api_verify_dpr(request, pk):
    """
    API for Project Head / Chief Engineer to verify or dispute a builder's EOD log.
    Dynamically updates the project's physical completion percentage and milestone stage progress.
    POST /builder/api/dpr/<pk>/verify/
    """
    dpr = get_object_or_404(DailyProgressReport.objects.select_related('project', 'milestone_stage'), pk=pk)
    project = dpr.project
    stage = dpr.milestone_stage
    previous_status = dpr.verification_status

    action = request.POST.get('action', 'verify')
    notes = request.POST.get('notes', '').strip()
    advance = dpr.progress_increment_pct or Decimal('0.00')

    if action == 'verify':
        if previous_status != 'Verified by Engineer':
            if advance > 0:
                project.physical_progress_pct = min(Decimal('100.00'), project.physical_progress_pct + advance)
                if project.physical_progress_pct >= Decimal('100.00'):
                    project.status = 'Completed'
                project.save(update_fields=['physical_progress_pct', 'status'])

                if stage:
                    stage.progress_pct = min(Decimal('100.00'), stage.progress_pct + advance)
                    if stage.progress_pct >= Decimal('100.00'):
                        stage.is_blocked = False
                    stage.save(update_fields=['progress_pct', 'is_blocked'])

        dpr.verification_status = 'Verified by Engineer'
        if notes:
            dpr.engineer_notes = notes
        dpr.save(update_fields=['verification_status', 'engineer_notes'])

    elif action == 'dispute':
        if previous_status == 'Verified by Engineer':
            if advance > 0:
                project.physical_progress_pct = max(Decimal('0.00'), project.physical_progress_pct - advance)
                if project.physical_progress_pct < Decimal('100.00') and project.status == 'Completed':
                    project.status = 'On Track'
                project.save(update_fields=['physical_progress_pct', 'status'])

                if stage:
                    stage.progress_pct = max(Decimal('0.00'), stage.progress_pct - advance)
                    stage.save(update_fields=['progress_pct'])

        dpr.verification_status = 'Flagged Discrepancy'
        if notes:
            dpr.engineer_notes = notes
        dpr.save(update_fields=['verification_status', 'engineer_notes'])
    else:
        return JsonResponse({'success': False, 'error': 'Invalid verification action.'}, status=400)

    # Fetch updated verified DPR timeline for dynamic chart syncing
    verified_dprs = project.builder_dprs.filter(verification_status='Verified by Engineer').order_by('report_date')
    chart_labels = [d.report_date.strftime('%b %d') for d in verified_dprs]
    chart_increments = [float(d.progress_increment_pct) for d in verified_dprs]
    chart_manpower = [d.total_manpower for d in verified_dprs]

    return JsonResponse({
        'success': True,
        'status': dpr.verification_status,
        'message': f"DPR status updated to {dpr.verification_status}. Project progress now at {project.physical_progress_pct}%.",
        'new_project_progress': float(project.physical_progress_pct),
        'new_status': project.status,
        'financial_progress_pct': float(project.financial_progress_pct),
        'fund_gap_pct': float(project.fund_gap_pct),
        'has_fund_mismatch': project.has_fund_mismatch,
        'stage_id': stage.id if stage else None,
        'stage_progress': float(stage.progress_pct) if stage else None,
        'chart_data': {
            'labels': chart_labels,
            'increments': chart_increments,
            'manpower': chart_manpower,
        }
    })
