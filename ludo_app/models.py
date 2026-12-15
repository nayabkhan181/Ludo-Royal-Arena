"""Django models for Ludo Royal Arena economy, dice skins, transactions, and offline sync."""
from django.db import models


class DiceSkin(models.Model):
    RARITY_COMMON = "common"
    RARITY_RARE = "rare"
    RARITY_EPIC = "epic"
    RARITY_LEGENDARY = "legendary"

    RARITY_CHOICES = [
        (RARITY_COMMON, "Common"),
        (RARITY_RARE, "Rare"),
        (RARITY_EPIC, "Epic"),
        (RARITY_LEGENDARY, "Legendary"),
    ]

    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=80)
    rarity = models.CharField(max_length=20, choices=RARITY_CHOICES, default=RARITY_COMMON)
    description = models.CharField(max_length=200)
    price = models.PositiveIntegerField(default=0)
    is_animated = models.BooleanField(default=False)
    css_class = models.CharField(max_length=60)
    accent_color = models.CharField(max_length=20, default="#ffffff")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "price", "id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.price} coins)"


class PlayerEconomy(models.Model):
    user_uid = models.CharField(max_length=128, unique=True, db_index=True)
    coins = models.PositiveIntegerField(default=250)
    equipped_skin = models.ForeignKey(
        DiceSkin,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipped_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.user_uid}: {self.coins} coins"


class OwnedDiceSkin(models.Model):
    player = models.ForeignKey(PlayerEconomy, on_delete=models.CASCADE, related_name="owned_skins")
    skin = models.ForeignKey(DiceSkin, on_delete=models.CASCADE, related_name="owners")
    acquired_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("player", "skin")
        ordering = ["acquired_at"]

    def __str__(self) -> str:
        return f"{self.player.user_uid} owns {self.skin.slug}"


class CoinTransaction(models.Model):
    TX_STARTER = "starter_bonus"
    TX_MATCH_WIN = "match_win"
    TX_MATCH_PLAY = "match_participation"
    TX_OFFLINE_SYNC = "offline_sync"
    TX_SHOP_BUY = "shop_purchase"

    TX_CHOICES = [
        (TX_STARTER, "Starter Bonus"),
        (TX_MATCH_WIN, "Match Victory Reward"),
        (TX_MATCH_PLAY, "Match Participation Reward"),
        (TX_OFFLINE_SYNC, "Offline Match Sync Reward"),
        (TX_SHOP_BUY, "Dice Skin Purchase"),
    ]

    player = models.ForeignKey(PlayerEconomy, on_delete=models.CASCADE, related_name="transactions")
    amount = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    tx_type = models.CharField(max_length=32, choices=TX_CHOICES)
    reference_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    description = models.CharField(max_length=220)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["player", "reference_id"],
                condition=~models.Q(reference_id=""),
                name="unique_player_reference_id",
            )
        ]

    def __str__(self) -> str:
        sign = "+" if self.amount >= 0 else ""
        return f"{self.player.user_uid} {sign}{self.amount} ({self.tx_type})"


class OfflineMatchSync(models.Model):
    client_match_id = models.CharField(max_length=128, unique=True, db_index=True)
    player_uid = models.CharField(max_length=128, db_index=True)
    mode = models.CharField(max_length=32)
    speed_mode = models.CharField(max_length=16)
    winner_color = models.CharField(max_length=16)
    reward_coins = models.PositiveIntegerField(default=0)
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-synced_at"]

    def __str__(self) -> str:
        return f"{self.client_match_id} ({self.player_uid}: +{self.reward_coins})"
