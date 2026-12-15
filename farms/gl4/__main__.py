"""gl4 farm loop. Start (and end) state: the potion vendor's trade screen is open (Hollow
Village). See AGENTS.md in this directory.

    sh android/bin/tg gl4 [N]      N rounds (default: forever)

Each round: sell every unlocked item (wanted items, triglav/wanted.py, are locked instead; potions
are kept), buy a potion if there is none, close the shop, play route.ev (walk to the fight area),
wait until the map is still (no monster moving), then repeatedly open the chest nearest the
character and wait until the map is still again, until no chest is left. Wanted items are taken,
others are taken while the inventory has room (sold at the next visit) and discarded when it is
full. Then check on the stats panel that Kills is still 0 and play exit.ev (walk back, open the
shop). The first read with the HP below HP_MIN % while waiting for the map to be still, the
potion is drunk; the next low read (or no potion), or if Kills is not 0, quit and log in again
instead (triglav/login.py, first save slot)
and play to_shop.ev (walk to the potion vendor, open the shop). The loop stops right after
selling, with the shop still open. Prints "sold N" per visit to the shop and "found <name>:
<description>" per wanted item. A wanted item with the inventory full stops the loop (exit 0,
gl4_full.png).
`touch gl4.stop` finishes the current round (sells) and stops; `kill $(cat gl4.pid)` stops now.
Log: gl4.log; on failure the screenshot is kept as gl4_fail.png.
Needs wm size 720x1522 (the layout shared with the iPhone).
"""
import os
import sys
import time

from android import macro
from triglav import actions, files, login, loop, loot, potion, shop
from android.device import check, hold, pause, save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import floor, hp, inventory, item_info, template

TAG = "gl4"
STOP = "gl4.stop"
ROUTE = "farms/gl4/route.ev"
EXIT = "farms/gl4/exit.ev"
TO_SHOP = "farms/gl4/to_shop.ev"  # after logging in: walk to the potion vendor, open the shop

STILL_WAIT = 100  # s until the map is still (no monster moving)
# Right after the route the monsters have not come yet and the map is already still: wait this
# long first (watching the HP) before waiting for the map to be still.
ARRIVE_WAIT = 5
# Before the route: wait (HP regenerates) until the HP is at least HP_FULL % (vision.hp reads a
# full bar as 99%). The trade screen hides the HP bar, so this is after closing the shop.
HP_FULL = 99
HP_FULL_WAIT = 100
# The water (and the character's effects) on the field give 0.005-0.0067 every ~6 s even with no
# monster left (motion.STILL 0.003 is measured on 26F).
STILL = 0.007
# Monsters that DR reflection cannot kill (winged, red hair; one or two) stand left / left-below
# of where the route ends and keep attacking: they and their attacks move here all the time.
# Left out of the motion check. Measured at 720x1920 with two of them (30 s heat map: moving
# y 850-1250, x 72-455): (60, 700, 460, 1300) 40/40 still (median 0.0017, max 0.0057); the
# earlier (60, 700, 430, 1000) was 38/40 moving. A killable monster dying inside the box is not
# seen moving. 720x1522: the map is centered, the 720x1920 y minus 199.
IMMORTAL = ((60, 501, 460, 1101),)
# Only the chests near where the route ends (px, see loot.open_chests), so exit.ev still finds
# its way back.
CHEST_DIST = 150
# While waiting for the map to be still (reads ~1 s apart): HP below HP_MIN % -> drink the
# potion the first time, log in again the next time (or if there is no potion). A single read
# counts: the HP can drop from 24% to 0% between two reads.
HP_MIN = 50
# The gl areas all show "01" top left: only used to tell that the game has loaded.
FLOOR = 1
FLOOR_WAIT = 15  # s after logging in until the floor is read on screen
SLOT = 1  # save slot (triglav.login.SLOTS)
SHOP_WAIT = 5  # s after to_shop.ev until the trade screen is open
CLOSE_WAIT = 3  # s after "back" until the trade screen is gone
# Potion: the first row of the potion vendor's list (the cheapest item, 500 gold). Hold it for
# the buy detail, the buy button is where "sell" is. The detail is open when the "take"-like
# ring is there (1.0, list 0.0) and the yellow Gold bar is dimmed. A tap on empty space closes
# it without buying.
POTION_ROW = (360, 190)  # 720x1522: the row is y 140-242
BUY = actions.SELL


class Failed(Exception):
    pass


def buy_detail(img):
    """Name on the buy detail, or None if it is not open."""
    if item_info.rings(img)[0] < 0.9 or inventory.vendor_open(img):
        return None
    return item_info._read_name(img) or ""


def buy_potion():
    """With the potion vendor's trade screen open: buy one potion. Returns its slot."""
    hold(*POTION_ROW, 1000, "Potion (first row)")
    pause(0.2, "(the buy detail opens a moment after the hold)")
    name = check("buy detail (name)", buy_detail)
    if name is None:
        raise Failed("buy detail did not open")
    if "POTION" not in name.upper():
        tap(*actions.CLOSE_DETAIL, "close the buy detail")
        raise Failed(f"the first row is {name!r}, not the potion")
    tap(*BUY, "buy")
    deadline = time.time() + 3
    while not (slots := check("potion slots", potion.slots)):
        if time.time() > deadline:
            raise Failed("no potion in the inventory after buying")
        pause(0.3)
    files.items_log(f"{TAG} buy Potion")
    return slots[0]


class FieldWatch(potion.Watch):
    """on_frame while waiting on the field: the trade screen must not be open (the character
    walked to the vendor: wrong route); it also hides the HP bar (read as 0%). The first low
    read a potion is drunk, the next one raises LowHp: one read is enough (waiting for a second
    read once let the HP drop from 24% to 0%)."""
    def __init__(self, hp_min):
        super().__init__(TAG, hp_min, reads=1, max_drinks=1)

    def __call__(self, img):
        if inventory.vendor_open(img):
            raise Failed("the shop opened on the field (did the route go wrong?)")
        super().__call__(img)


def close_shop(sold):
    actions.leave_shop(sold)
    deadline = time.time() + CLOSE_WAIT
    while check("shop open", inventory.vendor_open):
        if time.time() > deadline:
            raise Failed("the shop did not close")
        pause(0.3)


def relogin(why, shot=None):
    log(f"{why}: log in again")
    if shot:
        safely(save_screenshot, shot)
    files.items_log(f"{TAG} {why}: relogin")
    step(6, "relogin, walk to the potion vendor")
    # An open trade screen covers the pause button.
    if check("shop open", inventory.vendor_open):
        tap(*actions.BACK, "back (close the shop)"); pause(1)
    login.relogin(tap, SLOT)
    deadline = time.time() + FLOOR_WAIT
    while (f := floor.floor(screenshot())) != FLOOR:
        if time.time() > deadline:
            raise Failed(f"floor {FLOOR} not read after logging in (floor {f})")
        time.sleep(0.5)
    macro.play(TO_SHOP)


def visit_shop():
    """Step 1: sell (potions are kept), buy a potion if there is none. Returns (sold, free)."""
    deadline = time.time() + SHOP_WAIT
    while not check("shop open", inventory.vendor_open):
        if time.time() > deadline:
            raise Failed("the potion vendor's shop is not open")
        pause(0.5)
    sold, free = shop.sell(TAG, keep=potion.slots)
    if check("potion slots", potion.slots):
        return sold, free
    if free <= 0:
        raise Failed("no room for a potion")
    log(f"  potion in {buy_potion()}")
    return sold, free - 1


def round_(sold, free):
    step(2, "close the shop, route (walk to the fight area)")
    close_shop(sold)
    deadline = time.time() + HP_FULL_WAIT
    while check(f"hp >= {HP_FULL}%", hp.hp) < HP_FULL:
        if time.time() > deadline:
            raise Failed(f"HP not full after {HP_FULL_WAIT} s")
        time.sleep(1)
    macro.play(ROUTE)
    tap(*login.HEART, "heart")
    step(3, f"open the chests ({free} free inventory slot(s))")
    watch = FieldWatch(HP_MIN)
    try:
        deadline = time.time() + ARRIVE_WAIT
        while time.time() < deadline:
            watch(screenshot())
            time.sleep(1)
        loot.open_chests(TAG, free, STILL_WAIT, watch,
                         keep_others=True, still=STILL,
                         max_dist=CHEST_DIST, ignore=IMMORTAL,
                         make_room=potion.MakeRoom(TAG, watch), spare=potion.count)
    except loot.LowHp as e:
        relogin(str(e), f"{TAG}_hp.png")
        return
    step(4, "check that Kills is 0")
    kills = actions.read_kills()
    if kills != 0:
        safely(save_screenshot, f"{TAG}_kills.png")
        actions.close_stats()
        relogin(f"Kills {kills}")
        return
    actions.close_stats()
    step(5, "exit (walk back, open the shop)")
    macro.play(EXIT)


def run(n):
    for f in (ROUTE, EXIT, TO_SHOP):
        if not os.path.exists(f):
            raise Failed(f"{f} missing: record it (see farms/gl4/AGENTS.md)")
    for t in (actions.CHEST, potion.POTION, potion.GREATER):
        try:
            template.load(t)
        except FileNotFoundError:
            raise Failed(f"cannot read {t} (broken deploy? run ./android/deploy.sh again)") from None
    loop.stop_requested(STOP)
    rounds = 0
    while True:
        sold, free = visit_shop()
        if n and rounds >= n:
            break
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        round_(sold, free)
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main():
    set_file("gl4.log")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    loop.catch_signals()
    with loop.pidfile("gl4.pid"):
        try:
            run(n)
        except loot.InventoryFull as e:
            set_step("-"); log(f"=== {e}")
            print(e)
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except (Failed, loot.Failed, shop.Failed, actions.PanelError) as e:
            set_step("-"); log(f"=== failed: {e}")
            safely(save_screenshot, f"{TAG}_fail.png")
            return 1
        except Exception:
            log_exception()
            safely(save_screenshot, f"{TAG}_fail.png")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
