from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe
from .models import Device


@require_safe
def index(request):
    # Пошук за частиною назви: /?q=Мережа. Порожній q повертає весь перелік.
    q = request.GET.get("q", "").strip()
    # Один агрегований запит: кількість і середня температура для кожного пристрою.
    devices = Device.objects.annotate(
        reading_count=Count("measurements"),
        mean_temperature=Avg("measurements__temperature"),
    ).order_by("serial")
    if q:
        devices = devices.filter(name__icontains=q)
    return render(request, "monitoring/index.html", {"devices": devices, "q": q})


@require_safe
def device_detail(request, pk):
    device = get_object_or_404(Device, pk=pk)
    # Від найновішого вимірювання (Meta.ordering = ["-measured_at", "-pk"]).
    measurements = device.measurements.all()
    return render(request, "monitoring/detail.html",
                  {"device": device, "measurements": measurements})
