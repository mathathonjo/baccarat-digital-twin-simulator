"""
程式 3：期望值是多少？點數一直重複，算不算規律？

不用安裝任何套件，直接執行（幾秒）：

    python 3_math.py

這個程式不靠抽樣，所以沒有運氣成分。
期望值是把所有發牌組合算一遍；重複格數和達標機會，是用這些機率推算的近似值。
"""
from fractions import Fraction
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # 讓中文在各種電腦都能正常顯示

# ───────────── 可以自己改的設定 ─────────────
CLASSMATES = 40                  # 一班有幾個人
HANDS = [60, 70, 80]             # 一靴牌打幾局（一般約 60 到 80 局）
BANKROLL = 10_000                # 本金
DAILY = 0.12                     # 課程的計劃：每天賺 12%（一天兩場，每場 6%）
DAYS = 22                        # 打幾天
MAX_BETS = 5                     # 每場最多押幾注
# ──────────────────────────────────────────


def banker_draws(banker, third):
    """莊家要不要補牌。third 是閒家補的那張，閒家沒補就是 None。"""
    if third is None:
        return banker <= 5
    return (banker <= 2
            or banker == 3 and third != 8
            or banker == 4 and 2 <= third <= 7
            or banker == 5 and 4 <= third <= 7
            or banker == 6 and 6 <= third <= 7)


def exact_table():
    """把 8 副牌所有發牌組合算一遍，得到每一組點數（閒幾點, 莊幾點）的精確機率。"""
    left = [128] + [32] * 9                       # 0 點 128 張，1 到 9 點各 32 張
    table = {(p, b): Fraction(0) for p in range(10) for b in range(10)}

    def draw(chance, total):
        """抽一張牌：逐個點數試，抽完再放回去。"""
        for v in range(10):
            c = chance * left[v] / total
            left[v] -= 1
            yield v, c
            left[v] += 1

    for p1, c1 in draw(Fraction(1), 416):
        for b1, c2 in draw(c1, 415):
            for p2, c3 in draw(c2, 414):
                for b2, c4 in draw(c3, 413):
                    p, b = (p1 + p2) % 10, (b1 + b2) % 10
                    if p >= 8 or b >= 8 or (p >= 6 and b >= 6):
                        table[p, b] += c4         # 不用補牌
                    elif p >= 6:                  # 閒家不補，莊家補
                        for b3, c5 in draw(c4, 412):
                            table[p, (b + b3) % 10] += c5
                    else:
                        for p3, c5 in draw(c4, 412):
                            if banker_draws(b, p3):
                                for b3, c6 in draw(c5, 411):
                                    table[(p + p3) % 10, (b + b3) % 10] += c6
                            else:
                                table[(p + p3) % 10, b] += c5
    return table


def session(banker, player, tie, bets=MAX_BETS, net=0):
    """每場最多押 MAX_BETS 注，每注本金的三十分之一，莊閒各押一半。先賺到 6% 的機會。
    net 是現在賺了幾注的百分之一。賺到 180（6%）或輸到 360（12%）就停。"""
    if net >= 180:
        return 1.0
    if net <= -360 or bets == 0:
        return 0.0
    go = lambda change: session(banker, player, tie, bets - 1, net + change)
    return (tie * go(0) + .5 * (banker * go(95) + player * go(-100))
            + .5 * (player * go(100) + banker * go(-100)))


def main():
    print("\n計算中……")
    table = {k: float(v) for k, v in exact_table().items()}
    banker = sum(v for (p, b), v in table.items() if b > p)
    player = sum(v for (p, b), v in table.items() if p > b)
    tie = sum(v for (p, b), v in table.items() if p == b)

    print("\n【一】期望值：每押 100 元，長期平均輸贏多少")
    print(f"   莊贏 {banker:.2%}，閒贏 {player:.2%}，和局 {tie:.2%}")
    print(f"   押莊：{100 * (.95 * banker - player):+.2f} 元（贏了只賠 95）")
    print(f"   押閒：{100 * (player - banker):+.2f} 元")

    print("\n【二】把每一局的點數填進 10×10 的表，純靠運氣會有多少格重複")
    for n in HANDS:
        used = sum(1 - (1 - v) ** n for v in table.values())
        twice = sum(1 - (1 - v) ** n - n * v * (1 - v) ** (n - 1) for v in table.values())
        print(f"   打 {n} 局：用了 {used:.0f} 格，其中 {twice:.0f} 格出現兩次以上 ＝ {twice / used:.0%}")

    different = 1.0
    for i in range(CLASSMATES):
        different *= (365 - i) / 365
    print(f"\n【三】{CLASSMATES} 個人裡面，有兩個人同一天生日的機會：{1 - different:.1%}")

    chance = session(banker, player, tie)
    print(f"\n【四】每天賺 {DAILY:.0%}，連續 {DAYS} 天：{BANKROLL:,} → {BANKROLL * (1 + DAILY) ** DAYS:,.0f}")
    print("   算術沒錯，問題是幾乎每一場都要達標。")
    print(f"   就算每場都押滿 {MAX_BETS} 注，一場賺到 6% 的機會也只有 {chance:.1%}。")
    print(f"   {DAYS * 2} 場全部達標的機會：{chance ** (DAYS * 2):.0e}，等於沒有。請看程式 2。\n")


if __name__ == "__main__":
    main()
