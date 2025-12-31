
import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from FinMind.data import DataLoader
from option_pricing import Black76

# API Token (優先從環境變數讀取，否則請自行填入)
API_TOKEN = os.environ.get("FINMIND_API_TOKEN", "YOUR_API_TOKEN_HERE")

def get_data(start_date, end_date):
    """
    抓取選擇權與期貨資料
    """
    dl = DataLoader()
    if API_TOKEN and API_TOKEN != "YOUR_API_TOKEN_HERE":
        dl.login_by_token(api_token=API_TOKEN)

    print(f"正在抓取選擇權資料 ({start_date} ~ {end_date})...")
    option_data = dl.taiwan_option_daily(
        option_id="TXO",
        start_date=start_date,
        end_date=end_date
    )

    print(f"正在抓取期貨資料 ({start_date} ~ {end_date})...")
    future_data = dl.taiwan_futures_daily(
        futures_id="TX",
        start_date=start_date,
        end_date=end_date
    )

    return option_data, future_data

def calculate_historical_volatility(future_data, window=20):
    """
    計算歷史波動率 (Annualized Historical Volatility)
    :param future_data: 期貨日資料 DataFrame
    :param window: 計算窗口天數
    :return: 波動率字典 {date: volatility}
    """
    # 確保資料按日期排序
    future_data = future_data.sort_values('date')

    # 我們需要連續的時間序列來計算波動率。
    # 這裡使用近月期貨的收盤價來計算大盤波動率。
    # 簡化：取每天最近月合約的收盤價串成一個序列。

    daily_close = []
    for date, group in future_data.groupby('date'):
        sorted_group = group.sort_values('contract_date')
        if not sorted_group.empty:
            daily_close.append({'date': date, 'close': sorted_group.iloc[0]['close']})

    df_close = pd.DataFrame(daily_close)
    if df_close.empty:
        return {}

    df_close['log_ret'] = np.log(df_close['close'] / df_close['close'].shift(1))

    # 計算移動標準差並年化 (假設一年 252 交易日)
    df_close['volatility'] = df_close['log_ret'].rolling(window=window).std() * np.sqrt(252)

    # 轉為字典
    vol_dict = df_close.set_index('date')['volatility'].to_dict()

    # 填補缺失值 (用最近的有效值或平均值)
    # 這裡簡單處理：若當天無值，往前找。
    last_vol = 0.2
    filled_vol = {}
    for date in df_close['date']:
        v = vol_dict.get(date)
        if not np.isnan(v):
            last_vol = v
        filled_vol[date] = last_vol

    return filled_vol

def process_data(option_data, future_data, risk_free_rate=0.015):
    """
    整合資料並計算理論價格與 Greeks
    """
    results = []

    # 計算歷史波動率
    # 注意：需要足夠的歷史資料才能計算。若傳入的 future_data 只有一天，無法計算。
    # 實務上應抓取過去 N 天的資料。
    # 這裡檢查 future_data 的天數，若不足則使用預設值。
    vol_dict = calculate_historical_volatility(future_data)

    # 將期貨資料轉為以日期與contract_date為鍵的字典，方便查詢
    # 注意：台指期與台指選的 contract_date 格式可能需要對齊 (例如都是 '202405')
    # 期貨通常有近月、遠月，選擇權也是。這裡簡化，假設我們針對每個選擇權合約，找同到期日的期貨價格作為 Underlying Price (F)。
    # 如果找不到同到期日的期貨，可以使用最近月期貨並調整，這裡暫時使用「同到期日」匹配。

    # 針對每一天，決定使用 regular 或 after_market
    # 這比全域過濾更穩健，因為不同日期可能狀況不同
    # 但為了簡化，且我們已知我們主要處理 target_date，這裡針對每一天分組處理可能會比較好。
    # 不過為了效率，我們先建立一個包含所需資料的價格查找表。

    # 優化策略：
    # 1. 對於期貨價格 (用於定價)，我們希望優先使用 'regular'，若無則 'after_market'。
    #    但要注意，必須是「同一天」的比較。

    future_prices = {}

    # 按日期分組處理期貨資料
    for date, group in future_data.groupby('date'):
        # 該日是否有 regular
        if 'regular' in group['trading_session'].values:
            target_session = 'regular'
        else:
            target_session = 'after_market'

        # 只取用選定 session 的資料
        session_data = group[group['trading_session'] == target_session]
        for _, row in session_data.iterrows():
             future_prices[(row['date'], row['contract_date'])] = row['close']

    # 選擇權資料同樣邏輯處理
    # 但這裡我們不是要建立查找表，而是要迭代計算。
    # 為了方便，我們過濾掉不需要的 session row。

    filtered_option_data = []
    for date, group in option_data.groupby('date'):
        if 'regular' in group['trading_session'].values:
            target_session = 'regular'
        else:
            target_session = 'after_market'

        filtered_option_data.append(group[group['trading_session'] == target_session])

    if filtered_option_data:
        option_data = pd.concat(filtered_option_data)
    else:
        # 如果是空的 (雖然不太可能)，就保持原樣或回傳空
        return pd.DataFrame()

    # 為了避免完全匹配不到，我們也建立一個 (date -> nearby_future_price) 的映射
    # 使用近月合約 (Contract Date 最小的)
    daily_nearby_future = {}

    for date, group in future_data.groupby('date'):
        # 排序 contract_date
        sorted_group = group.sort_values('contract_date')
        if not sorted_group.empty:
            # 取最近月
            nearby = sorted_group.iloc[0]
            daily_nearby_future[date] = nearby['close']

        for _, row in group.iterrows():
             future_prices[(row['date'], row['contract_date'])] = row['close']

    # 處理每一筆選擇權資料
    for _, row in option_data.iterrows():
        date = row['date']
        contract_date = row['contract_date']
        strike = row['strike_price']
        call_put = row['call_put'] # 'call' or 'put'
        market_price = row['close']

        # 標的物匹配邏輯
        # 若是月選 (6碼)，直接找同月份期貨
        # 若是週選 (包含 'W')，找該週所屬月份的期貨。例如 '202405W1' -> 找 '202405' 期貨
        future_contract = contract_date
        if 'W' in contract_date:
            future_contract = contract_date.split('W')[0]

        underlying_price = future_prices.get((date, future_contract))

        # 如果找不到特定合約的期貨，改用當日近月期貨作為替代
        if underlying_price is None:
            underlying_price = daily_nearby_future.get(date)

        if underlying_price is None:
            print(f"Skipping {date} {contract_date}: No underlying price found.")
            continue

        # 計算到期時間 T (年化)
        # 這裡需要知道 contract_date 的具體結算日。
        # 簡易作法：假設 contract_date 為該月第三個週三 (月選) 或該週週三 (週選)。
        # 這裡先簡化：利用 'settlement_price' 是否存在來判斷是否已到期？不，這是日資料。
        # 為了計算 T，我們需要一個函式把 contract_date 轉為日期。

        # 暫時用一個簡單的估計：如果是 '202405'，設為 2024-05-15 (假設)。
        # 更精確的做法是建立結算日表。
        try:
            maturity_date = get_maturity_date(contract_date)
            current_date = datetime.strptime(date, "%Y-%m-%d")

            days_to_maturity = (maturity_date - current_date).days
            if days_to_maturity <= 0:
                T = 0.0001 # 即將到期或當天
            else:
                T = days_to_maturity / 365.0
        except:
            continue

        # 波動率 Sigma
        # 優先使用當日歷史波動率，若無則使用固定值
        sigma = vol_dict.get(date, 0.2)
        if sigma == 0 or np.isnan(sigma):
            sigma = 0.2

        # 建立模型
        model = Black76(F=underlying_price, K=strike, T=T, r=risk_free_rate, sigma=sigma)

        theo_price = model.price(call_put)
        delta = model.delta(call_put)
        gamma = model.gamma()
        vega = model.vega()
        theta = model.theta(call_put)
        rho = model.rho(call_put)

        results.append({
            'date': date,
            'contract_date': contract_date,
            'strike_price': strike,
            'call_put': call_put,
            'market_price': market_price,
            'underlying_price': underlying_price,
            'theoretical_price': theo_price,
            'delta': delta,
            'gamma': gamma,
            'vega': vega,
            'theta': theta,
            'rho': rho,
            'diff': theo_price - market_price
        })

    return pd.DataFrame(results)

def get_maturity_date(contract_str):
    """
    推算結算日。
    格式: '202405' (月選) 或 '202405W1' (週選)
    簡單邏輯：
    - 月選：該月第三個週三
    - 週選：W1第一週三, W2第二週三... (稍微複雜，這裡先簡化處理)
    """
    # 這裡只實作簡單版本，實際應用建議查表或引入 holidays 庫計算交易日
    year = int(contract_str[:4])
    month = int(contract_str[4:6])

    # 找該月第三個週三
    first_day = datetime(year, month, 1)
    # 0 = Mon, 2 = Wed
    # First Wednesday
    offset = (2 - first_day.weekday() + 7) % 7
    first_wed = first_day + timedelta(days=offset)
    third_wed = first_wed + timedelta(weeks=2)

    if 'W' not in contract_str:
        return third_wed
    else:
        # 週選處理 (粗略)
        week_num = int(contract_str.split('W')[1])
        # W1 is usually the 1st Wednesday? Or it depends.
        # Taiwan Weekly options: expire on every Wednesday.
        # W1 expires on 1st Wed? W2 on 2nd?
        # Regular monthly option expires on 3rd Wed.
        # So W1, W2, (Monthly), W4, W5.
        # FinMind data might label W3 as Monthly? Or explicit W3?
        # Assume W{n} means the n-th Wednesday.
        nth_wed = first_wed + timedelta(weeks=week_num - 1)
        return nth_wed

if __name__ == "__main__":
    # 為了計算歷史波動率，我們需要往前抓一段時間的期貨資料
    target_date = "2024-05-15"
    start_history = "2024-04-01"

    # 抓取期貨歷史資料用於計算波動率
    dl = DataLoader()
    dl.login_by_token(api_token=API_TOKEN)
    print(f"正在抓取期貨歷史資料 ({start_history} ~ {target_date})...")
    future_history = dl.taiwan_futures_daily(futures_id="TX", start_date=start_history, end_date=target_date)

    # 抓取目標日期的選擇權資料
    print(f"正在抓取選擇權資料 ({target_date})...")
    option_data = dl.taiwan_option_daily(option_id="TXO", start_date=target_date, end_date=target_date)

    # 期貨資料也只取目標日期用於定價匹配，但波動率計算用 future_history
    # 這裡稍微調整 process_data 介面或邏輯
    # 簡單作法：將 future_history 傳入 process_data，它會計算波動率並建立價格表

    if not option_data.empty and not future_history.empty:
        df_results = process_data(option_data, future_history)

        # 只保留目標日期的結果
        df_results = df_results[df_results['date'] == target_date]

        print("計算完成。前幾筆結果：")
        print(df_results.head())

        # 儲存結果
        df_results.to_csv("option_valuation_daily.csv", index=False)
    else:
        print("無資料可計算。")
