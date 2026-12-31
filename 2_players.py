"""
程式 2：電腦玩家照課程的規則打 22 天，最後剩多少錢？

先安裝套件（只要做一次）：

    python -m pip install numpy numba

再執行：

    python 2_players.py              1 萬個玩家，約 1 分鐘
    python 2_players.py 200000       20 萬個玩家，跟影片一模一樣，約 1 至 5 分鐘

同一批牌、同樣的切入點，會有兩組玩家：
    抄數字：照課程的規則押
    丟硬幣：在同樣的時候下注，但押哪一邊用丟硬幣決定

想改規則，只要改下面「可以自己改的設定」，存檔後再執行一次。
"""
import csv
import os
import sys
import time

import numpy as np
from numba import get_num_threads, njit, prange

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # 讓中文在各種電腦都能正常顯示

# ───────────── 可以自己改的設定 ─────────────
PLAYERS = 10_000           # 幾個玩家（也可以寫在指令後面）
DAYS = 22                  # 每人打幾天
BANKROLL = 10_000          # 每人本金
BET_PART = 30              # 每注押本金的幾分之一。30 就是三十分之一

TAKE_PROFIT = 0.06         # 一場賺 6% 就收工
STOP_LOSS = 0.12           # 一場輸到 12% 就停手，當天不再打（每場分開算）
SHOES_PER_DAY = 2          # 一天打幾場，每場一靴牌
MAX_BETS_PER_SHOE = 5      # 每場最多押幾注

TIMES_BEFORE_BET = 2       # 同一組點數要先出現幾次，而且結果都一樣，才開始押。2 就是「第三次出現才押」
SAME_CARDS = False         # 改成 True：不只點數一樣，連每張牌的點數都要一樣
REVERSE = False            # 改成 True：故意跟課程相反，它說押莊就押閒
CARDS_LEFT = 14            # 切牌卡放在倒數第幾張，看到它之後再打最後一局。1 副牌是 52，2 副牌是 104。不要小於 14

SEED = 1000                # 影片用的亂數種子。規則和人數不變，就會得到跟影片一模一樣的數字
                           # 20 萬人會用到 SEED 到 SEED + 19，想換一批牌請差很多，例如 2000、3000
# ──────────────────────────────────────────

if CARDS_LEFT < 14:
    sys.exit("CARDS_LEFT 不能小於 14，不然最後一局可能不夠牌。")

GROUP = 10_000             # 每 1 萬個玩家用一組亂數（改了就跟影片對不上）
TICK = 40                  # 把一注切成 40 份來算：押莊贏賺 38 份（95%），押閒贏賺 40 份


# ── 亂數產生器（xoshiro256**）：每台電腦都會洗出一樣的牌 ──
@njit(cache=True)
def rotate(x, k):
    return (x << np.uint64(k)) | (x >> np.uint64(64 - k))


@njit(cache=True)
def start_random(seed):
    s = np.empty(4, np.uint64)
    x = np.uint64(seed)
    for i in range(4):
        x = x + np.uint64(0x9E3779B97F4A7C15)
        z = x
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        s[i] = z ^ (z >> np.uint64(31))
    return s


@njit(cache=True)
def next_random(s):
    out = rotate(s[1] * np.uint64(5), 7) * np.uint64(9)
    t = s[1] << np.uint64(17)
    s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]
    s[2] ^= t
    s[3] = rotate(s[3], 45)
    return out


@njit(cache=True)
def shuffle(cards, s):
    """洗牌：由最後一張開始，每張跟前面隨機一張交換。每個亂數拆成兩半，用兩次。"""
    half = False
    r = np.uint64(0)
    for i in range(cards.size - 1, 0, -1):
        if half:
            x = r >> np.uint64(32); half = False
        else:
            r = next_random(s); x = r & np.uint64(0xFFFFFFFF); half = True
        j = np.int64((x * np.uint64(i + 1)) >> np.uint64(32))
        t = cards[i]; cards[i] = cards[j]; cards[j] = t


# ── 百家樂 ──
@njit(cache=True)
def point(card):
    return card + 1 if card < 9 else 0            # 0 到 8 是 A 到 9；10、J、Q、K 是 0 點


@njit(cache=True)
def banker_draws(banker, third):
    """莊家要不要補牌。third 是閒家補的那張，閒家沒補就是 -1。"""
    if third < 0:
        return banker <= 5
    return (banker <= 2 or (banker == 3 and third != 8)
            or (banker == 4 and 2 <= third <= 7)
            or (banker == 5 and 4 <= third <= 7)
            or (banker == 6 and 6 <= third <= 7))


@njit(cache=True)
def play_shoe(cards, cards_left, same_cards, pair, winner):
    """打完一靴牌。pair 記下每局的點數組合，winner 記下誰贏（1 莊、0 閒、2 和）。回傳總共幾局。"""
    burn = point(cards[0])
    pos = 1 + (burn if burn else 10)              # 開新靴先翻一張，再照點數棄牌
    n = 0
    last_hand = False
    while True:
        p1 = point(cards[pos]); b1 = point(cards[pos + 1])
        p2 = point(cards[pos + 2]); b2 = point(cards[pos + 3])
        pos += 4
        player = (p1 + p2) % 10; banker = (b1 + b2) % 10
        p3 = -1; b3 = -1
        if player < 8 and banker < 8:             # 有人 8 點或 9 點就不補牌
            if player <= 5:
                p3 = point(cards[pos]); pos += 1
            if banker_draws(banker, p3):
                b3 = point(cards[pos]); pos += 1
            if p3 >= 0:
                player = (player + p3) % 10
            if b3 >= 0:
                banker = (banker + b3) % 10
        winner[n] = 1 if banker > player else (0 if player > banker else 2)
        if same_cards:                            # 每張牌都要一樣（頭兩張不分先後）
            pair[n] = ((((min(p1, p2) * 10 + max(p1, p2)) * 11 + p3 + 1) * 10 + min(b1, b2)) * 10 + max(b1, b2)) * 11 + b3 + 1
        else:                                     # 只看兩邊的總點數
            pair[n] = player * 10 + banker
        n += 1
        if last_hand:
            return n
        if cards.size - pos <= cards_left:        # 看到切牌卡，再打最後一局
            last_hand = True


@njit(cache=True)
def find_bets(n, pair, winner, times, side):
    """照課程的規則找切入點。side[i] 是第 i 局要押哪一邊（1 莊、0 閒、-1 不押）。"""
    after = np.full(n, -1, np.int64)              # 每一局之後，下一個不是和局的局是誰贏
    side[:n] = -1
    previous = -1
    for i in range(n - 1):
        if winner[i] == 2:                        # 和局不算，直接跳過
            continue
        if previous >= 0:
            after[previous] = winner[i]
        previous = i
        count = 0; bankers = 0                    # 同一組點數之前出現過幾次，之後有幾次是莊贏
        for j in range(i):
            if winner[j] != 2 and pair[j] == pair[i]:
                count += 1
                bankers += after[j]
        if count >= times and (bankers == 0 or bankers == count):
            side[i + 1] = 1 if bankers else 0     # 之前每次都一樣，下一局就跟著押


@njit(cache=True)
def one_group(seed, players, days, bank, part, target, stop, shoes_per_day, max_bets,
              times, same_cards, reverse, cards_left, final, count):
    """final[0] 是抄數字、final[1] 是丟硬幣。
    count：0 局數 1 牌靴 2 切入點(不含和局) 3 猜中 4 有切入點的牌靴 5 押了幾注 6 打了幾場 7 達標幾場
    8 切入點開和局幾次 9 每個切入點都押一注的總輸贏（以 1/40 注計）"""
    s = start_random(seed)
    cards = np.empty(416, np.int64)
    for i in range(416):
        cards[i] = i % 13                         # 8 副牌，共 416 張
    pair = np.empty(110, np.int64); winner = np.empty(110, np.int64); side = np.empty(110, np.int64)
    money = np.empty(2); today = np.empty(2); stopped = np.empty(2, np.bool_)
    for p in range(players):
        money[:] = bank
        for _ in range(days):
            today[:] = 0.0; stopped[:] = False
            for _ in range(shoes_per_day):
                shuffle(cards, s)
                n = play_shoe(cards, cards_left, same_cards, pair, winner)
                find_bets(n, pair, winner, times, side)
                next_random(s); next_random(s)    # 影片那次同時測了三種規則（跟最近一次、第三次才押、
                coin1 = next_random(s); coin2 = next_random(s)   # 連每張牌都一樣），每種用兩個亂數。照樣取，牌才會一模一樣
                next_random(s); next_random(s)
                count[0] += n; count[1] += 1
                found = False
                for i in range(n):
                    if side[i] < 0:
                        continue
                    found = True
                    if reverse:
                        side[i] = 1 - side[i]
                    if winner[i] == 2:
                        count[8] += 1
                    else:
                        count[2] += 1
                        count[3] += side[i] == winner[i]
                        count[9] += (38 if side[i] == 1 else 40) if side[i] == winner[i] else -40
                count[4] += found
                for who in range(2):              # 0 抄數字，1 丟硬幣
                    if stopped[who]:
                        continue
                    net = 0; k = 0; hit = False
                    for i in range(n):
                        if side[i] < 0:
                            continue
                        if k == max_bets:
                            break
                        if who == 0:
                            bet = side[i]
                        else:
                            coin = coin1 if k < 64 else coin2
                            bet = np.int64((coin >> np.uint64(k & 63)) & np.uint64(1))
                        k += 1                    # 和局退回，但也算押了一注
                        if winner[i] != 2:
                            if bet == winner[i]:
                                net += 38 if bet == 1 else 40
                            else:
                                net -= 40
                        if net >= target:
                            hit = True
                            break
                        if net <= -stop:
                            stopped[who] = True
                            break
                    today[who] += net * money[who] / (TICK * part)     # 每注金額照當天早上的本金算
                    if who == 0:
                        count[5] += k; count[6] += 1; count[7] += hit
            for who in range(2):
                money[who] = max(0.0, money[who] + today[who])
        final[0, p] = money[0]; final[1, p] = money[1]


@njit(parallel=True, cache=True)
def play(seeds, sizes, days, bank, part, target, stop, shoes_per_day, max_bets,
         times, same_cards, reverse, cards_left):
    final = np.zeros((len(seeds), 2, sizes.max())); count = np.zeros((len(seeds), 10), np.int64)
    for g in prange(len(seeds)):
        one_group(seeds[g], sizes[g], days, bank, part, target, stop, shoes_per_day, max_bets,
                  times, same_cards, reverse, cards_left, final[g], count[g])
    return final, count


def simulate(players, show=True):
    """回傳（每個玩家最後的本金, 統計數字）。"""
    target = int(np.ceil(round(TAKE_PROFIT * TICK * BET_PART, 6)))
    stop = int(np.ceil(round(STOP_LOSS * TICK * BET_PART, 6)))
    sizes = np.array([min(GROUP, players - f) for f in range(0, players, GROUP)], np.int64)
    seeds = SEED + np.arange(len(sizes), dtype=np.int64)
    t0, parts, count, step = time.time(), [], 0, max(1, get_num_threads())
    for a in range(0, len(sizes), step):
        f, c = play(seeds[a:a + step], sizes[a:a + step], DAYS, float(BANKROLL), BET_PART, target, stop,
                    SHOES_PER_DAY, MAX_BETS_PER_SHOE, TIMES_BEFORE_BET, SAME_CARDS, REVERSE, CARDS_LEFT)
        parts += [f[i][:, :m] for i, m in enumerate(sizes[a:a + step])]
        count = count + c.sum(0)
        if show:
            print(f"\r完成 {sizes[:a + step].sum():,} / {players:,}（{time.time() - t0:.0f} 秒）", end="", flush=True)
    return np.concatenate(parts, 1), count


def main():
    try:
        players = int(sys.argv[1].replace(",", "")) if len(sys.argv) > 1 else PLAYERS
    except ValueError:
        players = 0
    if players < 1:
        sys.exit("玩家人數請輸入數字，例如：python 2_players.py 200000")
    print(f"\n{players:,} 個玩家，每人帶 {BANKROLL:,}，打 {DAYS} 天。第一次執行要多等約半分鐘準備。\n")
    final, c = simulate(players)
    goal = BANKROLL * (1 + TAKE_PROFIT * SHOES_PER_DAY) ** DAYS

    print("\n\n" + "─" * 52)
    print(f"總共發了　　　　：{c[0]:,} 局牌（{c[1]:,} 靴）")
    if c[2]:
        print(f"切入點　　　　　：{c[2]:,} 次（和局不算）")
        print(f"猜中　　　　　　：{c[3] / c[2]:.2%}")
        print(f"每押 100 元平均輸贏：{100 * c[9] / TICK / (c[2] + c[8]):+.2f} 元")
    print(f"等得到切入點的牌靴：{c[4] / c[1]:.1%}")
    print(f"平均每場押　　　：{c[5] / c[6]:.1f} 注，{c[7] / c[6]:.1%} 的場次賺到 {TAKE_PROFIT:.0%}")
    print("─" * 52)
    print("　　　　　　　　　　　抄數字　　　丟硬幣")
    rows = [("站在正中間的人剩下", lambda x: f"{np.median(x):,.0f}"),
            ("輸錢的人　　　　　", lambda x: f"{(x < BANKROLL - 1e-6).mean():.1%}"),
            ("每千人有幾個翻倍　", lambda x: f"{(x >= 2 * BANKROLL).mean() * 1000:.1f}"),
            ("最好的那個人　　　", lambda x: f"{x.max():,.0f}"),
            (f"達到 {goal:,.0f} 的人", lambda x: f"{(x >= round(goal)).sum()} 個")]
    for name, f in rows:
        print(f"{name}　{f(final[0]):>9}　{f(final[1]):>9}")
    print("─" * 52)

    print("\n抄數字的玩家，最後剩多少錢（每一格代表約 1% 的玩家）：")
    edges = [0, .4, .6, .8, 1, 1.2, 1.5, 2, float("inf")]
    for lo, hi in zip(edges, edges[1:]):
        share = ((final[0] >= lo * BANKROLL) & (final[0] < hi * BANKROLL)).mean()
        name = f"{lo * BANKROLL:>8,.0f} 以上　　　" if hi == float("inf") else f"{lo * BANKROLL:>8,.0f} 到 {hi * BANKROLL:>8,.0f}"
        print(f"{name}｜{'█' * round(share * 100)} {share:.1%}")

    name = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my_result.csv")
    try:
        with open(name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["玩家", "抄數字最後本金", "丟硬幣最後本金"])
            for i in range(players):
                w.writerow([i + 1, f"{final[0, i]:.2f}", f"{final[1, i]:.2f}"])
        print("\n每個玩家的結果已存到 my_result.csv，可以用 Excel 打開。")
    except PermissionError:
        print("\nmy_result.csv 正在被 Excel 打開，所以沒有存檔。關掉 Excel 再跑一次就可以。")


if __name__ == "__main__":
    main()
