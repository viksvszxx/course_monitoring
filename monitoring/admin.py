from django.contrib import admin
from .models import Device, Measurement, Passport, Tag


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ["name", "serial", "owner"]
    list_filter = ["owner"]
    search_fields = ["name", "serial"]
    filter_horizontal = ["tags"]


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ["device", "temperature", "measured_at"]
    list_filter = ["device"]


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ["device", "location"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name"]
