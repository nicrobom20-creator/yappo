# Review games and wardrobe

The current memory game (`POST /api/games/memory`) and dialogue scenes (`/api/games/dialogue`) stay as they are. The list below is the new review contract. Nothing here calls an LLM. Words come from lessons the student has already finished. A student with no finished lesson gets only the first unit.

`/api/me` field `outfit` stays a single item id (the body piece, otherwise the first worn piece) so the current companion keeps drawing. The full map is `equipped` on the shop.

## Games

`GET /api/games`

```json
[
  {"id": "phrase_rush", "name": "Собери фразу на скорость", "reward": 15, "best": 0, "plays_today": 0},
  {"id": "parrot_mistake", "name": "Попугай перепутал", "reward": 15, "best": 0, "plays_today": 0},
  {"id": "pairs", "name": "Слова на тропе", "reward": 20, "best": 0, "plays_today": 0}
]
```

`best` is the best score, 0–100. `reward` is the coin payout for a round at 50% or better.

`POST /api/games/{id}/start` with `id` one of `phrase_rush`, `parrot_mistake`, `pairs`.

```json
{"round_id": "ab12cd34ef567890", "items": [], "time_limit_s": 60}
```

`time_limit_s` is 60, 45, and 60. The server stores the answer key for 10 minutes. The client never receives it.

- `phrase_rush` items: `{"id": "p0", "prompt": "Чай, пожалуйста", "tokens": ["please.", "A", "tea,"]}`. Tokens are shuffled. Submit `answers["p0"]` as the phrase string or as the tokens in order.
- `parrot_mistake` items: `{"id": "m0", "prompt": "…", "words": ["A", "coffee,", "please."], "options": ["tea,", "coffee,", "water"]}`. Exactly one word is wrong, swapped for another learned word. Submit `{"index": 1, "word": "tea,"}`.
- `pairs` items: twelve cards, `{"id": "w0", "kind": "word"|"translation", "text": "Hello"}`. Submit `answers["w0"] = "t0"` for each word card. Always six pairs when the learned set has six; fewer only if the finished lessons really have fewer.

`POST /api/games/{id}/finish`

```json
{"round_id": "…", "answers": {}, "elapsed_ms": 8000}
```

```json
{"score": 100, "correct": 4, "total": 4, "coins_earned": 15, "streak": 3, "best": 100, "new_best": true}
```

`score` is `correct / total` as a percent. Coins (`reward`) are added only when `correct / total` is at least 50%, and at most five paying rounds per game per local day. Later rounds still update `score` and `best`. A finished round counts for the streak and does not spend a free lesson. `elapsed_ms` below 3000 / 2000 / 4000 is rejected, the round is closed, and a second finish is `409`. An expired round (10 minutes) is rejected too. One finish per `round_id`.

`GET /api/games/leaderboard`

```json
{"scope": "self", "board": [{"name": "Аня", "score": 100, "you": true}]}
```

`score` is the sum of review-round scores in the last seven days. `scope` is `friends` when the student has a referrer or someone they invited, and the board is that group plus the student. With no referral links, `scope` is `self` and the board is only that student.

## Wardrobe

Each item has `slot` (`head`, `face`, `neck`, `body`, `accessory`), `rarity` (`common`, `rare`, `epic`, `legendary`), and `set` (`london`, `newyork`, `sydney`, `rome`, or `null`). Legendary is the previous Premium-only pieces. Two face pieces were added (`shades`, `blush`) so that slot is not only glasses and earrings.

`GET /api/shop` keeps `coins`, `premium`, `boosts`, and `items` (`id`, `name`, `price`, `premium`, `blurb`, `owned`, `equipped`, `locked`) and adds `slot`, `rarity`, `set` on each item.

```json
{
  "equipped": {"head": "", "face": "", "neck": "scarf", "body": "trench", "accessory": ""},
  "sets": [
    {"id": "london", "name": "Лондон", "items": ["trench", "ribbon"], "owned_count": 1, "total": 2, "bonus_coins": 30, "claimed": false}
  ]
}
```

City sets are built from the city clothes and the chapter keepsakes: London `trench` + `ribbon` (30), New York `hoodie` + `scarf` (30), Sydney `linen` + `star` (30), Rome `wrap` (40).

One item per slot. `POST /api/shop/equip` `{"item_id": "scarf"}` puts it in its slot and replaces whatever was there. `POST /api/shop/unequip` `{"slot": "neck"}` clears that slot. `POST /api/shop/sets/{id}/claim` pays `bonus_coins` once when every piece in the set is owned. A second claim is `409`. Buy and boost are unchanged, and Premium-only items stay locked without Premium.

A user who already had `equipped` set to one item id is migrated into the matching slot. The map lives in `equipped_slots`.
