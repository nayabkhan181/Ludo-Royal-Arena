from django.contrib import admin
from ludo_app.models import CoinTransaction, DiceSkin, OfflineMatchSync, OwnedDiceSkin, PlayerEconomy


@admin.register(DiceSkin)
class DiceSkinAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "rarity", "price", "is_animated", "sort_order")
    ordering = ("sort_order", "price")


@admin.register(PlayerEconomy)
class PlayerEconomyAdmin(admin.ModelAdmin):
    list_display = ("user_uid", "coins", "equipped_skin", "updated_at")
    search_fields = ("user_uid",)


@admin.register(OwnedDiceSkin)
class OwnedDiceSkinAdmin(admin.ModelAdmin):
    list_display = ("player", "skin", "acquired_at")


@admin.register(CoinTransaction)
class CoinTransactionAdmin(admin.ModelAdmin):
    list_display = ("player", "tx_type", "amount", "balance_after", "reference_id", "created_at")
    list_filter = ("tx_type",)


@admin.register(OfflineMatchSync)
class OfflineMatchSyncAdmin(admin.ModelAdmin):
    list_display = ("client_match_id", "player_uid", "mode", "speed_mode", "reward_coins", "synced_at")
