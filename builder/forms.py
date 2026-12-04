from django import forms
from .models import DailyProgressReport, NoticeResponse
from monitor.models import AreaProject, MilestoneStage


class BuilderLoginForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 transition font-medium',
            'placeholder': 'e.g. builder_apex',
            'autocomplete': 'username',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 transition font-medium',
            'placeholder': 'Enter portal password',
            'autocomplete': 'current-password',
        })
    )


class DailyProgressReportForm(forms.ModelForm):
    class Meta:
        model = DailyProgressReport
        fields = [
            'project',
            'milestone_stage',
            'report_date',
            'skilled_workers',
            'unskilled_workers',
            'machinery_deployed',
            'progress_increment_pct',
            'work_summary',
            'roadblocks_encountered',
            'site_photo',
        ]
        widgets = {
            'project': forms.Select(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'id': 'dpr-project-select',
            }),
            'milestone_stage': forms.Select(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'id': 'dpr-stage-select',
            }),
            'report_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
            }),
            'skilled_workers': forms.NumberInput(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'min': '0',
                'placeholder': 'e.g. 18',
            }),
            'unskilled_workers': forms.NumberInput(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'min': '0',
                'placeholder': 'e.g. 35',
            }),
            'machinery_deployed': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'placeholder': 'e.g. 2 Batching Plants, 1 Piling Rig, 3 Tippers, 1 Mobile Crane',
            }),
            'progress_increment_pct': forms.NumberInput(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'step': '0.01',
                'min': '0',
                'max': '100',
                'placeholder': '0.50',
            }),
            'work_summary': forms.Textarea(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'rows': 4,
                'placeholder': 'Describe exact linear meters poured, reinforcement tied, utility diversions completed, or inspections conducted during today’s shifts...',
            }),
            'roadblocks_encountered': forms.Textarea(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'rows': 2,
                'placeholder': 'List any site stoppages, unseasonable heavy rain, material transport hold-ups, or unmapped sewer lines encountered...',
            }),
            'site_photo': forms.FileInput(attrs={
                'class': 'w-full text-xs text-slate-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-slate-900 file:text-white hover:file:bg-slate-800 cursor-pointer',
            }),
        }

    def __init__(self, *args, **kwargs):
        contractor = kwargs.pop('contractor', None)
        super().__init__(*args, **kwargs)

        if contractor:
            self.fields['project'].queryset = AreaProject.objects.filter(contractor=contractor)
            # Pre-filter stages based on first project or initial project if available
            initial_project = self.initial.get('project') or (self.instance.project if self.instance.pk else None)
            if not initial_project and self.fields['project'].queryset.exists():
                initial_project = self.fields['project'].queryset.first()

            if initial_project:
                self.fields['milestone_stage'].queryset = MilestoneStage.objects.filter(project=initial_project)
            else:
                self.fields['milestone_stage'].queryset = MilestoneStage.objects.none()
        else:
            self.fields['project'].queryset = AreaProject.objects.all()
            self.fields['milestone_stage'].queryset = MilestoneStage.objects.all()


class NoticeResponseForm(forms.ModelForm):
    class Meta:
        model = NoticeResponse
        fields = ['formal_explanation', 'corrective_action_plan']
        widgets = {
            'formal_explanation': forms.Textarea(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'rows': 4,
                'placeholder': 'Provide factual explanations addressing the cited schedule slip, material specification query, or financial advance utilization...',
            }),
            'corrective_action_plan': forms.Textarea(attrs={
                'class': 'w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-slate-900 font-medium',
                'rows': 4,
                'placeholder': 'Detail mandatory remedial measures (e.g. mobilising 2.0x double shift, additional batching plants, or expediting long-lead components)...',
            }),
        }
