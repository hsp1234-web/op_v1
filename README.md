
# 選擇權理論價值計算與每日統計 (Option Theoretical Value Calculation & Daily Statistics)

本專案利用 FinMind API 抓取台指期與台指選擇權的日成交資訊，結合 Black-76 模型計算選擇權的理論價格與 Greeks (Delta, Gamma, Vega, Theta, Rho)，以供後續避險策略討論與分析使用。

## 功能特色 (Features)

*   **自動化資料抓取**: 透過 FinMind API 自動下載指定日期範圍的期貨與選擇權資料。
*   **理論定價模型**: 實作 Black-76 模型 (適用於期貨選擇權) 與 Black-Scholes 模型。
*   **Greeks 計算**: 提供完整的風險參數計算 (Delta, Gamma, Vega, Theta, Rho)。
*   **歷史波動率估計**: 自動計算標的物 (台指期) 的歷史波動率，作為模型輸入。
*   **每日統計報表**: 輸出 CSV 檔案，包含市場價格、理論價格與價差分析。

## 安裝需求 (Prerequisites)

請確保已安裝 Python 3.8+ 與以下套件：

```bash
pip install pandas numpy scipy FinMind
```

## 使用方式 (Usage)

1.  **設定 API Token**:
    請在 `daily_valuation.py` 中填入您的 FinMind API Token。

    ```python
    API_TOKEN = "YOUR_API_TOKEN"
    ```

2.  **執行計算**:
    直接執行 `daily_valuation.py` 腳本。預設會抓取特定日期的資料進行計算。

    ```bash
    python daily_valuation.py
    ```

3.  **查看結果**:
    程式執行完畢後，會產出 `option_valuation_daily.csv` 檔案，內容包含：
    *   `date`: 日期
    *   `contract_date`: 合約月份/週別
    *   `strike_price`: 履約價
    *   `call_put`: 買權 (call) 或賣權 (put)
    *   `market_price`: 市場收盤價
    *   `theoretical_price`: 模型理論價
    *   `delta`, `gamma`, `vega`, `theta`, `rho`: 風險係數
    *   `diff`: 理論價 - 市場價

## 專案結構 (Project Structure)

*   `daily_valuation.py`: 主程式，負責資料抓取、處理與輸出。
*   `option_pricing.py`: 選擇權定價模型模組，包含 `Black76` 與 `BlackScholes` 類別。

## 注意事項 (Notes)

*   本程式預設使用「盤後/夜盤」(after_market) 資料進行測試，因部分日期可能缺乏日盤 (regular) 資料。
*   波動率計算採用過去一段時間的歷史波動率，實務上亦可考慮使用隱含波動率 (VIX) 或其他估計方法。
*   Greeks 計算基於理論模型，僅供參考。

## 授權 (License)

MIT License
