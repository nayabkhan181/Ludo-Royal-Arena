"""
Atomic Coin Economy, Dice Skin Shop, Player Inventory, and Offline Reward Validation.
"""
from __future__ import annotations

from typing import Any

from django.db import IntegrityError, transaction

from ludo_app.models import (
    CoinTransaction,
    DiceSkin,
    OfflineMatchSync,
    OwnedDiceSkin,
    PlayerEconomy,
)

STARTER_COINS = 250

# Configurable server-side coin rewards per mode & difficulty
MATCH_COIN_REWARDS: dict[str, dict[str, int]] = {
    "easy": {"win": 60, "play": 15},
    "medium": {"win": 100, "play": 25},
    "fast": {"win": 80, "play": 20},
    "friends": {"win": 110, "play": 30},
    "pass_and_play": {"win": 75, "play": 20},
}

DEFAULT_DICE_SKINS = [
    {
        "slug": "classic-ivory",
        "name": "Classic Ivory",
        "rarity": DiceSkin.RARITY_COMMON,
        "description": "Timeless polished ivory dice with crisp obsidian pips.",
        "price": 0,
        "is_animated": False,
        "css_class": "dice-skin-classic",
        "accent_color": "#f8fafc",
        "sort_order": 1,
    },
    {
        "slug": "crimson-ruby",
        "name": "Crimson Ruby",
        "rarity": DiceSkin.RARITY_RARE,
        "description": "Translucent ruby-red finish with bright pearl pips.",
        "price": 150,
        "is_animated": False,
        "css_class": "dice-skin-ruby",
        "accent_color": "#ef4444",
        "sort_order": 2,
    },
    {
        "slug": "cobalt-sapphire",
        "name": "Cobalt Sapphire",
        "rarity": DiceSkin.RARITY_RARE,
        "description": "Deep royal sapphire cube with luminous ice pips.",
        "price": 200,
        "is_animated": False,
        "css_class": "dice-skin-sapphire",
        "accent_color": "#3b82f6",
        "sort_order": 3,
    },
    {
        "slug": "emerald-neon",
        "name": "Emerald Neon",
        "rarity": DiceSkin.RARITY_EPIC,
        "description": "Animated neon-emerald glow pulsing on every roll.",
        "price": 300,
        "is_animated": True,
        "css_class": "dice-skin-neon",
        "accent_color": "#10b981",
        "sort_order": 4,
    },
    {
        "slug": "cyber-pulse",
        "name": "Cyber Synthwave",
        "rarity": DiceSkin.RARITY_EPIC,
        "description": "Animated violet-cyan holographic edges with glowing pips.",
        "price": 450,
        "is_animated": True,
        "css_class": "dice-skin-cyber",
        "accent_color": "#a855f7",
        "sort_order": 5,
    },
    {
        "slug": "solar-gold",
        "name": "Solar Crown Gold",
        "rarity": DiceSkin.RARITY_LEGENDARY,
        "description": "Animated 24K royal gold shimmer crafted for champions.",
        "price": 650,
        "is_animated": True,
        "css_class": "dice-skin-gold",
        "accent_color": "#fbbf24",
        "sort_order": 6,
    },
    {
        "slug": "royal-prismatic",
        "name": "Royal Prismatic",
        "rarity": DiceSkin.RARITY_LEGENDARY,
        "description": "Animated iridescent aura shifting across royal spectrums.",
        "price": 950,
        "is_animated": True,
        "css_class": "dice-skin-prismatic",
        "accent_color": "#ec4899",
        "sort_order": 7,
    },
]


def ensure_default_skins() -> list[DiceSkin]:
    """Ensure the catalog of DiceSkin rows exists in the database."""
    if DiceSkin.objects.count() < len(DEFAULT_DICE_SKINS):
        for item in DEFAULT_DICE_SKINS:
            DiceSkin.objects.update_or_create(slug=item["slug"], defaults=item)
    return list(DiceSkin.objects.all())


def serialize_skin(skin: DiceSkin) -> dict[str, Any]:
    return {
        "slug": skin.slug,
        "name": skin.name,
        "rarity": skin.rarity,
        "rarity_label": skin.get_rarity_display(),
        "description": skin.description,
        "price": skin.price,
        "is_animated": skin.is_animated,
        "css_class": skin.css_class,
        "accent_color": skin.accent_color,
    }


def ensure_player_economy(user_uid: str) -> PlayerEconomy:
    """Get or atomically initialize a player's coin balance and starter dice skin."""
    ensure_default_skins()
    starter_skin = DiceSkin.objects.get(slug="classic-ivory")

    with transaction.atomic():
        player, created = PlayerEconomy.objects.select_for_update().get_or_create(
            user_uid=user_uid,
            defaults={"coins": STARTER_COINS, "equipped_skin": starter_skin},
        )
        if not player.equipped_skin:
            player.equipped_skin = starter_skin
            player.save(update_fields=["equipped_skin", "updated_at"])

        OwnedDiceSkin.objects.get_or_create(player=player, skin=starter_skin)

        if created:
            CoinTransaction.objects.get_or_create(
                player=player,
                reference_id=f"starter:{user_uid}",
                defaults={
                    "amount": STARTER_COINS,
                    "balance_after": player.coins,
                    "tx_type": CoinTransaction.TX_STARTER,
                    "description": "Welcome Arena Starter Coins",
                },
            )
    return player


def get_player_economy_snapshot(user_uid: str | None) -> dict[str, Any]:
    ensure_default_skins()
    default_skin = serialize_skin(DiceSkin.objects.get(slug="classic-ivory"))
    if not user_uid:
        return {
            "coins": 0,
            "equipped_skin": default_skin,
            "owned_slugs": ["classic-ivory"],
            "owned_skins": [default_skin],
        }

    player = ensure_player_economy(user_uid)
    owned = [
        serialize_skin(o.skin)
        for o in player.owned_skins.select_related("skin").order_by("skin__sort_order")
    ]
    return {
        "coins": player.coins,
        "equipped_skin": serialize_skin(player.equipped_skin) if player.equipped_skin else default_skin,
        "owned_slugs": [s["slug"] for s in owned],
        "owned_skins": owned,
    }


def get_shop_catalog_for_user(user_uid: str | None) -> dict[str, Any]:
    skins = ensure_default_skins()
    snapshot = get_player_economy_snapshot(user_uid)
    owned_set = set(snapshot["owned_slugs"])
    equipped_slug = snapshot["equipped_skin"]["slug"]
    coins = snapshot["coins"]

    catalog = []
    for skin in skins:
        data = serialize_skin(skin)
        is_owned = skin.slug in owned_set
        is_equipped = skin.slug == equipped_slug
        data.update(
            {
                "is_owned": is_owned,
                "is_equipped": is_equipped,
                "can_afford": bool(user_uid) and coins >= skin.price,
            }
        )
        catalog.append(data)

    return {
        "coins": coins,
        "equipped_skin": snapshot["equipped_skin"],
        "catalog": catalog,
        "owned_skins": snapshot["owned_skins"],
    }


def buy_dice_skin(user_uid: str, skin_slug: str) -> dict[str, Any]:
    """Atomically validate balance, deduct coins, grant ownership, and record transaction."""
    ensure_default_skins()
    try:
        skin = DiceSkin.objects.get(slug=skin_slug)
    except DiceSkin.DoesNotExist as exc:
        raise ValueError("Selected dice skin does not exist.") from exc

    with transaction.atomic():
        player = ensure_player_economy(user_uid)
        player = PlayerEconomy.objects.select_for_update().get(pk=player.pk)

        if OwnedDiceSkin.objects.filter(player=player, skin=skin).exists():
            raise ValueError(f"You already own {skin.name}.")

        if player.coins < skin.price:
            raise ValueError(f"Need {skin.price} coins to unlock {skin.name} (you have {player.coins}).")

        player.coins -= skin.price
        player.equipped_skin = skin
        player.save(update_fields=["coins", "equipped_skin", "updated_at"])

        OwnedDiceSkin.objects.create(player=player, skin=skin)
        CoinTransaction.objects.create(
            player=player,
            amount=-skin.price,
            balance_after=player.coins,
            tx_type=CoinTransaction.TX_SHOP_BUY,
            reference_id=f"buy:{skin.slug}:{player.id}",
            description=f"Purchased {skin.name} dice skin",
        )

    return get_shop_catalog_for_user(user_uid)


def equip_dice_skin(user_uid: str, skin_slug: str) -> dict[str, Any]:
    """Equip an owned dice skin onto the player's account."""
    ensure_default_skins()
    try:
        skin = DiceSkin.objects.get(slug=skin_slug)
    except DiceSkin.DoesNotExist as exc:
        raise ValueError("Dice skin not found.") from exc

    with transaction.atomic():
        player = ensure_player_economy(user_uid)
        player = PlayerEconomy.objects.select_for_update().get(pk=player.pk)

        if not OwnedDiceSkin.objects.filter(player=player, skin=skin).exists():
            raise ValueError(f"Purchase {skin.name} in the Shop before equipping it.")

        player.equipped_skin = skin
        player.save(update_fields=["equipped_skin", "updated_at"])

    return get_shop_catalog_for_user(user_uid)


def compute_match_coin_reward(mode: str, speed_mode: str, is_winner: bool) -> int:
    """Compute server-authoritative coin reward for a match."""
    if mode in ("friends", "pass_and_play"):
        table = MATCH_COIN_REWARDS[mode]
    else:
        table = MATCH_COIN_REWARDS.get(speed_mode, MATCH_COIN_REWARDS["medium"])
    return table["win"] if is_winner else table["play"]


def award_match_coins(
    user_uid: str,
    match_id: str,
    mode: str,
    speed_mode: str,
    is_winner: bool,
    is_offline: bool = False,
) -> dict[str, Any]:
    """
    Atomically credit coins for a match using an idempotent reference_id
    so duplicate rewards cannot occur.
    """
    reward = compute_match_coin_reward(mode, speed_mode, is_winner)
    ref_id = f"match:{match_id}:{user_uid}"

    with transaction.atomic():
        player = ensure_player_economy(user_uid)
        player = PlayerEconomy.objects.select_for_update().get(pk=player.pk)

        if CoinTransaction.objects.filter(player=player, reference_id=ref_id).exists():
            return {"awarded": 0, "coins": player.coins, "duplicate": True}

        player.coins += reward
        player.save(update_fields=["coins", "updated_at"])

        tx_type = (
            CoinTransaction.TX_OFFLINE_SYNC
            if is_offline
            else (CoinTransaction.TX_MATCH_WIN if is_winner else CoinTransaction.TX_MATCH_PLAY)
        )
        label = "Victory" if is_winner else "Match"
        prefix = "Offline Sync " if is_offline else ""
        try:
            CoinTransaction.objects.create(
                player=player,
                amount=reward,
                balance_after=player.coins,
                tx_type=tx_type,
                reference_id=ref_id,
                description=f"{prefix}{label} Reward ({speed_mode.title()} / {mode.replace('_', ' ').title()})",
            )
        except IntegrityError:
            return {"awarded": 0, "coins": player.coins, "duplicate": True}

    return {"awarded": reward, "coins": player.coins, "duplicate": False}


def get_player_transactions(user_uid: str | None, limit: int = 30) -> list[dict[str, Any]]:
    if not user_uid:
        return []
    player = ensure_player_economy(user_uid)
    rows = player.transactions.all()[:limit]
    return [
        {
            "id": tx.id,
            "amount": tx.amount,
            "balance_after": tx.balance_after,
            "tx_type": tx.tx_type,
            "tx_label": tx.get_tx_type_display(),
            "description": tx.description,
            "created_at": tx.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for tx in rows
    ]


def get_economy_map_for_uids(uids: list[str]) -> dict[str, dict[str, Any]]:
    """Batch-fetch coin balances and equipped skins for match participants."""
    ensure_default_skins()
    default_skin = serialize_skin(DiceSkin.objects.get(slug="classic-ivory"))
    result: dict[str, dict[str, Any]] = {}
    clean_uids = [u for u in set(uids) if u]
    if not clean_uids:
        return result

    for uid in clean_uids:
        ensure_player_economy(uid)

    players = PlayerEconomy.objects.select_related("equipped_skin").filter(user_uid__in=clean_uids)
    for p in players:
        result[p.user_uid] = {
            "coins": p.coins,
            "equipped_skin": serialize_skin(p.equipped_skin) if p.equipped_skin else default_skin,
        }
    return result


def record_offline_sync_match(
    user_uid: str,
    client_match_id: str,
    cleaned_match: dict[str, Any],
    is_winner: bool,
) -> dict[str, Any]:
    """Validate and atomically record an offline match sync exactly once."""
    if not client_match_id:
        raise ValueError("Missing client_match_id.")
    if cleaned_match.get("duration_seconds", 0) < 5 or cleaned_match.get("total_turns", 0) < 2:
        raise ValueError("Offline match duration or turn count is too short to qualify for rewards.")

    with transaction.atomic():
        if OfflineMatchSync.objects.filter(client_match_id=client_match_id).exists():
            player = ensure_player_economy(user_uid)
            return {"duplicate": True, "awarded": 0, "coins": player.coins}

        reward_res = award_match_coins(
            user_uid=user_uid,
            match_id=client_match_id,
            mode=cleaned_match["mode"],
            speed_mode=cleaned_match["speed_mode"],
            is_winner=is_winner,
            is_offline=True,
        )
        OfflineMatchSync.objects.create(
            client_match_id=client_match_id,
            player_uid=user_uid,
            mode=cleaned_match["mode"],
            speed_mode=cleaned_match["speed_mode"],
            winner_color=cleaned_match["winner_color"],
            reward_coins=reward_res["awarded"],
        )
        return reward_res
