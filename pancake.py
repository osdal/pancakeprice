from web3 import Web3
from decimal import Decimal, getcontext

getcontext().prec = 60  # высокая точность для цены из sqrtPriceX96

RPC = "https://bsc-dataseed1.binance.org/"
w3 = Web3(Web3.HTTPProvider(RPC))

if not w3.is_connected():
    raise RuntimeError("Could not connect to RPC")
print(f"✅ Connected to RPC: {RPC}")

POOL_ADDRESS = Web3.to_checksum_address("0x92b7807bF19b7DDdf89b706143896d05228f3121")

# Полный ABI пула (сокращён до необходимых методов; это та же сигнатура, что ты прислал)
POOL_ABI = [
    {"inputs":[],"name":"slot0","outputs":[
        {"internalType":"uint160","name":"sqrtPriceX96","type":"uint160"},
        {"internalType":"int24","name":"tick","type":"int24"},
        {"internalType":"uint16","name":"observationIndex","type":"uint16"},
        {"internalType":"uint16","name":"observationCardinality","type":"uint16"},
        {"internalType":"uint16","name":"observationCardinalityNext","type":"uint16"},
        {"internalType":"uint32","name":"feeProtocol","type":"uint32"},
        {"internalType":"bool","name":"unlocked","type":"bool"}],
     "stateMutability":"view","type":"function"},
    {"inputs":[],"name":"liquidity","outputs":[{"internalType":"uint128","name":"","type":"uint128"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"token0","outputs":[{"internalType":"address","name":"","type":"address"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"token1","outputs":[{"internalType":"address","name":"","type":"address"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"fee","outputs":[{"internalType":"uint24","name":"","type":"uint24"}],"stateMutability":"view","type":"function"},
]

# Мини-ABI ERC20
ERC20_ABI = [
    {"constant":True,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"},
    {"constant":True,"inputs":[],"name":"symbol","outputs":[{"name":"","type":"string"}],"type":"function"},
    {"constant":True,"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"name":"","type":"uint256"}],"type":"function"},
]

pool = w3.eth.contract(address=POOL_ADDRESS, abi=POOL_ABI)

# базовая информация
token0_addr = pool.functions.token0().call()
token1_addr = pool.functions.token1().call()
fee_raw = pool.functions.fee().call()

t0 = w3.eth.contract(address=token0_addr, abi=ERC20_ABI)
t1 = w3.eth.contract(address=token1_addr, abi=ERC20_ABI)

# загрузим метаданные токенов
try:
    sym0 = t0.functions.symbol().call()
except Exception:
    sym0 = "TOKEN0"
try:
    sym1 = t1.functions.symbol().call()
except Exception:
    sym1 = "TOKEN1"

dec0 = t0.functions.decimals().call()
dec1 = t1.functions.decimals().call()

# цена и тик
slot0 = pool.functions.slot0().call()
sqrtPriceX96 = slot0[0]
tick = slot0[1]

# цена token0 -> token1
sp = Decimal(sqrtPriceX96)
Q96 = Decimal(2) ** 96
price_0_in_1 = (sp / Q96) ** 2 * (Decimal(10) ** (dec0 - dec1))

# фактические резервы (балансы контракта пула)
bal0_raw = t0.functions.balanceOf(POOL_ADDRESS).call()
bal1_raw = t1.functions.balanceOf(POOL_ADDRESS).call()

amt0 = Decimal(bal0_raw) / (Decimal(10) ** dec0)
amt1 = Decimal(bal1_raw) / (Decimal(10) ** dec1)

# Оценим TVL в $, используя цену из slot0 (для стейблов почти 1:1)
# Переводим всё в эквивалент token1 (USDC), затем считаем сумму
tvl_token1 = amt1 + amt0 * price_0_in_1
tvl_usd_m = tvl_token1  # USDC ≈ $1
tvl_usd_m_display = tvl_usd_m / Decimal(1_000_000)

# Вывод
print(f"Pool: {POOL_ADDRESS}")
print(f"Token0: {token0_addr} ({sym0}, {dec0} dec)")
print(f"Token1: {token1_addr} ({sym1}, {dec1} dec)")
print(f"Fee: {fee_raw/10000:.2f}%")
print(f"Price ({sym0} -> {sym1}): {price_0_in_1:.6f}")
print(f"Tick: {tick}")

print(f"Reserves:")
print(f"  {sym0}: {amt0:,.2f}")
print(f"  {sym1}: {amt1:,.2f}")

print(f"TVL (≈USD): {tvl_usd_m_display:,.2f} M")
