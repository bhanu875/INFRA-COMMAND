from django import forms
from .models import AreaProject, InspectionLog


class AreaProjectForm(forms.ModelForm):
    class Meta:
        model = AreaProject
        fields = [
            'title',
            'project_code',
            'area_zone',
            'sector',
            'contractor',
            'chief_engineer',
            'location_landmark',
            'sanctioned_budget_cr',
            'released_funds_cr',
            'spent_funds_cr',
            'start_date',
            'target_deadline',
            'status',
            'daily_penalty_rate_lakhs',
        ]
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'target_deadline': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Metro Line Phase 3 Elevated Corridor'}),
            'project_code': forms.TextInput(attrs={'placeholder': 'e.g. PRJ-MET-07'}),
            'chief_engineer': forms.TextInput(attrs={'placeholder': 'e.g. Er. Rajiv Singhal'}),
            'location_landmark': forms.TextInput(attrs={'placeholder': 'e.g. Ring Road Junction Pier 42'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'w-full px-3 py-2 border rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500')


class InspectionLogForm(forms.ModelForm):
    class Meta:
        model = InspectionLog
        fields = [
            'project',
            'inspector_name',
            'inspection_date',
            'physical_pct_recorded',
            'site_condition_tag',
            'remarks',
            'photo',
        ]
        widgets = {
            'inspection_date': forms.DateInput(attrs={'type': 'date'}),
            'inspector_name': forms.TextInput(attrs={'placeholder': 'e.g. Er. K. V. Ramanathan (SE)'}),
            'site_condition_tag': forms.TextInput(attrs={'placeholder': 'e.g. Satisfactory / Critical Blocker'}),
            'remarks': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Site observations and technical remarks...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != 'photo':
                field.widget.attrs.setdefault('class', 'w-full px-3 py-2 border rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500')
