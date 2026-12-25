from datetime import timedelta
from zoneinfo import ZoneInfo

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.template.response import TemplateResponse
from django.urls import path
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .alert_comparison import weekly_comparison
from .demo_dashboard import demo_context
from .fixture_refresh import SCHEDULE_TIMEZONE
from .models import CornerAlert
from .models import FixtureImportRun
from .models import GoalAlert
from .models import GoalDecision
from .models import GoalOpportunity
from .models import GoalPolicyRevision
from .models import GoalSample
from .models import KickoffAlert
from .models import LiveCornerMarketSnapshot
from .models import LiveMatchSample
from .models import Match
from .models import MatchAnalysisSnapshot
from .models import MatchTeamStatistics
from .models import TelegramCornerDelivery
from .models import TelegramYellowCardDelivery
from .models import YellowCardAlert
from .models import YellowCardForecast


class MatchTeamStatisticsInline(admin.TabularInline):
    model = MatchTeamStatistics
    fields = (
        "side",
        "corners",
        "yellow_cards",
        "shots_on_target",
        "is_final",
        "updated_at",
    )
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    inlines = (MatchTeamStatisticsInline,)
    list_display = (
        "remote_id",
        "season",
        "kickoff",
        "home_team",
        "away_team",
        "status",
        "provider_status",
        "home_goals",
        "away_goals",
    )
    list_filter = ("status", "season__competition")
    list_select_related = ("season__competition", "home_team", "away_team")
    search_fields = ("=remote_id", "home_team__name", "away_team__name")
    readonly_fields = (
        "remote_id",
        "season",
        "kickoff",
        "home_team",
        "away_team",
        "status",
        "provider_status",
        "home_goals",
        "away_goals",
        "home_penalties",
        "away_penalties",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False


@admin.register(FixtureImportRun)
class FixtureImportRunAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "started_at", "finished_at", "date_from", "date_to")
    list_filter = ("status",)
    ordering = ("-started_at",)
    readonly_fields = (
        "status",
        "started_at",
        "finished_at",
        "date_from",
        "date_to",
        "results",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(KickoffAlert)
class KickoffAlertAdmin(admin.ModelAdmin):
    list_display = ("match", "kickoff_mexico_city", "current_status", "created_at")
    list_select_related = ("match__home_team", "match__away_team")
    search_fields = (
        "=match__remote_id",
        "match__home_team__name",
        "match__away_team__name",
    )
    ordering = ("-created_at",)
    readonly_fields = ("match", "kickoff_mexico_city", "current_status", "created_at")

    @admin.display(description="Kickoff at alert (Mexico City)", ordering="kickoff")
    def kickoff_mexico_city(self, alert):
        local_kickoff = timezone.localtime(alert.kickoff, ZoneInfo(SCHEDULE_TIMEZONE))
        return local_kickoff.strftime("%Y-%m-%d %H:%M")

    @admin.display(description="Current match status", ordering="match__status")
    def current_status(self, alert):
        return alert.match.get_status_display()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MatchAnalysisSnapshot)
class MatchAnalysisSnapshotAdmin(admin.ModelAdmin):
    list_display = (
        "match",
        "kind",
        "captured_at",
        "match_status",
        "home_expected_corners",
        "away_expected_corners",
        "home_corners",
        "away_corners",
    )
    readonly_fields = (*list_display, "baseline_evidence")
    list_filter = ("kind", "match_status")
    list_select_related = ("match__home_team", "match__away_team")
    search_fields = (
        "=match__remote_id",
        "match__home_team__name",
        "match__away_team__name",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LiveMatchSample)
class LiveMatchSampleAdmin(admin.ModelAdmin):
    change_list_template = "admin/matches/sample_list.html"

    def get_urls(self):
        return [
            path(
                "comparison/",
                self.admin_site.admin_view(self.comparison),
                name="matches_livematchsample_comparison",
            ),
            path(
                "demo/",
                self.admin_site.admin_view(self.demo),
                name="matches_livematchsample_demo",
            ),
            *super().get_urls(),
        ]

    def comparison(self, request):
        if not self.has_view_permission(request) or not all(
            self.admin_site.get_model_admin(model).has_view_permission(request)
            for model in (CornerAlert, YellowCardAlert)
        ):
            raise PermissionDenied
        context = {
            **self.admin_site.each_context(request),
            "title": "Weekly alert comparison",
            **weekly_comparison(request.GET.get("week"), self.get_queryset(request)),
        }
        return TemplateResponse(request, "admin/matches/comparison.html", context)

    def demo(self, request):
        if not self.has_view_permission(request):
            raise PermissionDenied
        context = {
            **self.admin_site.each_context(request),
            "title": "Strategy demo",
            **demo_context(request.GET, self.get_queryset(request)),
        }
        return TemplateResponse(request, "admin/matches/demo.html", context)

    @admin.display(description="Strategy demo")
    def replay(self, sample):
        url = reverse("admin:matches_livematchsample_demo")
        return format_html(
            '<a href="{}?fixture={}">Replay match</a>', url, sample.match.remote_id
        )

    list_display = (
        "match",
        "elapsed_minute",
        "v1_chances",
        "v2_chances",
        "captured_at",
        "replay",
    )
    readonly_fields = (
        *list_display,
        "rivalry_label",
        "fixture",
        "team_statistics",
        "player_statistics",
        "forecasts",
        "shadow_forecasts",
    )
    list_select_related = ("match__home_team", "match__away_team")
    search_fields = ("=match__remote_id",)

    @admin.display(description="v1 home / away")
    def v1_chances(self, sample):
        return self.corner_chances(sample.forecasts)

    @admin.display(description="v2 home / away")
    def v2_chances(self, sample):
        return self.corner_chances(sample.shadow_forecasts)

    def corner_chances(self, forecasts):
        return " / ".join(
            f"{forecasts[side]['probability']:.0%}" if side in forecasts else "—"
            for side in MatchTeamStatistics.Side.values
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CornerAlert)
class CornerAlertAdmin(admin.ModelAdmin):
    list_display = ("match", "version", "side", "threshold", "chance", "created_at")
    readonly_fields = (*list_display, "sample", "recent_corner_totals")
    list_filter = ("version",)
    list_select_related = ("match__home_team", "match__away_team", "sample")
    search_fields = ("=match__remote_id",)

    @admin.display(description="Estimated chance", ordering="probability")
    def chance(self, alert):
        return f"{alert.probability:.0%}"

    @admin.display(description="Recent corner totals (newest first)")
    def recent_corner_totals(self, alert):
        if alert.version == CornerAlert.Version.V3:
            return "—"
        recent = alert.sample.forecasts[alert.side]["recent_results"]
        return ", ".join(str(item["corners"]) for item in recent)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LiveCornerMarketSnapshot)
class LiveCornerMarketSnapshotAdmin(admin.ModelAdmin):
    list_display = ("sample", "quote_status", "selected_market", "checked_at")
    readonly_fields = (
        *list_display,
        "provider_updated_at",
        "provider_minute",
        "quotes",
        "offset_forecasts",
        "candidate",
    )
    list_filter = ("quote_status",)
    list_select_related = ("sample__match__home_team", "sample__match__away_team")
    search_fields = ("=sample__match__remote_id",)
    ordering = ("-checked_at",)

    @admin.display(description="v3 shadow candidate")
    def selected_market(self, snapshot):
        candidate = snapshot.candidate
        if candidate:
            return (
                f"{candidate['scope'].title()} over {candidate['line']} "
                f"({candidate['probability']:.0%})"
            )
        return "—"

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TelegramCornerDelivery, TelegramYellowCardDelivery)
class TelegramDeliveryAdmin(admin.ModelAdmin):
    list_display = ("alert", "status", "message_id", "attempted_at")
    readonly_fields = (*list_display, "chat_id", "error")
    list_filter = ("status",)
    list_select_related = ("alert__match__home_team", "alert__match__away_team")
    ordering = ("-attempted_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(YellowCardForecast)
class YellowCardForecastAdmin(admin.ModelAdmin):
    list_display = (
        "sample",
        "version",
        "current_cards",
        "burst_cards",
        "probabilities",
    )
    readonly_fields = (
        *list_display,
        "quiet_minute",
        "quiet_cards",
        "burst_start_minute",
        "league_expected_total",
        "baseline_fixture_ids",
        "expected_remaining",
    )
    list_select_related = ("sample__match__home_team", "sample__match__away_team")
    search_fields = ("=sample__match__remote_id",)
    ordering = ("-sample__captured_at",)

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(YellowCardAlert)
class YellowCardAlertAdmin(admin.ModelAdmin):
    list_display = ("match", "target", "estimated_chance", "created_at")
    readonly_fields = (*list_display, "forecast")
    list_select_related = ("match__home_team", "match__away_team", "forecast")
    search_fields = ("=match__remote_id",)
    ordering = ("-created_at",)

    @admin.display(description="Estimated chance")
    def estimated_chance(self, alert):
        return f"{alert.probability:.0%}"

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyGoalAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(GoalSample)
class GoalSampleAdmin(ReadOnlyGoalAdmin):
    list_display = ("matchup", "competition", "fixture_id", "minute", "captured_at")
    search_fields = ("matchup", "competition", "=fixture_id")
    date_hierarchy = "captured_at"


class GoalReviewPeriod(admin.SimpleListFilter):
    title = "Mexico City review period"
    parameter_name = "review"

    def lookups(self, request, model_admin):
        return (
            ("24h", "Last 24 hours"),
            ("today", "Today"),
            ("yesterday", "Yesterday"),
        )

    def queryset(self, request, queryset):
        now = timezone.localtime(timezone=ZoneInfo(SCHEDULE_TIMEZONE))
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if self.value() == "24h":
            return queryset.filter(sample__captured_at__gte=now - timedelta(hours=24))
        if self.value() == "today":
            return queryset.filter(sample__captured_at__gte=midnight)
        if self.value() == "yesterday":
            return queryset.filter(
                sample__captured_at__gte=midnight - timedelta(days=1),
                sample__captured_at__lt=midnight,
            )
        return queryset


@admin.register(GoalAlert)
class GoalAlertAdmin(ReadOnlyGoalAdmin):
    change_list_template = "admin/matches/goal_alerts.html"
    list_display = (
        "local_time",
        "sample",
        "competition",
        "strategy",
        "score",
        "target",
        "outcome",
        "final_score",
    )
    list_select_related = ("sample",)
    list_filter = ("strategy", "outcome", GoalReviewPeriod, "sample__competition")
    search_fields = ("sample__matchup", "=fixture_id")
    fields = (
        "local_time",
        "fixture_id",
        "sample",
        "competition",
        "strategy",
        "score",
        "target",
        "evidence",
        "outcome",
        "final_score",
        "settled_at",
    )
    readonly_fields = ("local_time", "competition", "score", "target")

    @admin.display(description="Mexico City", ordering="sample__captured_at")
    def local_time(self, alert):
        return timezone.localtime(
            alert.sample.captured_at, ZoneInfo(SCHEDULE_TIMEZONE)
        ).strftime("%Y-%m-%d %H:%M")

    @admin.display(description="Competition")
    def competition(self, alert):
        return alert.sample.competition

    @admin.display(description="At alert")
    def score(self, alert):
        score = alert.sample.observation["score"]
        return f"{score['home']}-{score['away']}"

    @admin.display(description="Full time")
    def target(self, alert):
        return f"Over {alert.line}"

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if not hasattr(response, "context_data"):
            return response
        alerts = response.context_data["cl"].queryset
        counts = dict(
            alerts.order_by().values_list("outcome").annotate(count=Count("pk"))
        )
        hits = counts.get("hit", 0)
        graded = hits + counts.get("miss", 0)
        response.context_data.update(
            hits=hits,
            graded=graded,
            pending=counts.get("pending", 0),
            ungraded=counts.get("ungraded", 0),
            rate=f"{hits / graded:.1%}" if graded else "—",
        )
        return response


@admin.register(GoalPolicyRevision)
class GoalPolicyRevisionAdmin(ReadOnlyGoalAdmin):
    list_display = ("revision", "effective_at", "retired_at", "digest")


@admin.register(GoalOpportunity)
class GoalOpportunityAdmin(ReadOnlyGoalAdmin):
    list_display = (
        "anchor",
        "line",
        "state",
        "reason",
        "contributors",
        "updated_at",
        "policy",
    )
    list_filter = ("state", "policy", "reason")
    search_fields = ("=fixture_id", "anchor__matchup")
    list_select_related = ("anchor", "policy")


@admin.register(GoalDecision)
class GoalDecisionAdmin(ReadOnlyGoalAdmin):
    list_display = ("sample", "action", "reason", "policy", "decided_at")
    list_filter = ("action", "policy", "reason")
    search_fields = ("=sample__fixture_id", "sample__matchup")
    list_select_related = ("sample", "policy")
