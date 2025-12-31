
import numpy as np
from scipy.stats import norm
from abc import ABC, abstractmethod

class OptionPricingModel(ABC):
    @abstractmethod
    def price(self, option_type='call'):
        pass

    @abstractmethod
    def delta(self, option_type='call'):
        pass

    @abstractmethod
    def gamma(self):
        pass

    @abstractmethod
    def vega(self):
        pass

    @abstractmethod
    def theta(self, option_type='call'):
        pass

    @abstractmethod
    def rho(self, option_type='call'):
        pass

class Black76(OptionPricingModel):
    """
    Black-76 模型，適用於期貨選擇權 (如台指選擇權)。

    參數:
        F (float): 期貨價格 (標的物價格)
        K (float): 履約價
        T (float): 到期時間 (年化)
        r (float): 無風險利率 (年化)
        sigma (float): 波動率 (年化)
    """

    def __init__(self, F, K, T, r, sigma):
        self.F = float(F)
        self.K = float(K)
        self.T = float(T)
        self.r = float(r)
        self.sigma = float(sigma)

        # 避免除以零，若 T 極小則設為極小值
        if self.T <= 1e-6:
            self.T = 1e-6

        self.d1 = (np.log(self.F / self.K) + (0.5 * self.sigma ** 2) * self.T) / (self.sigma * np.sqrt(self.T))
        self.d2 = self.d1 - self.sigma * np.sqrt(self.T)
        self.discount_factor = np.exp(-self.r * self.T)

    def price(self, option_type='call'):
        """
        計算理論價格
        """
        if option_type.lower().startswith('c'):
            return self.discount_factor * (self.F * norm.cdf(self.d1) - self.K * norm.cdf(self.d2))
        elif option_type.lower().startswith('p'):
            return self.discount_factor * (self.K * norm.cdf(-self.d2) - self.F * norm.cdf(-self.d1))
        else:
            raise ValueError("option_type 必須是 'call' 或 'put'")

    def delta(self, option_type='call'):
        if option_type.lower().startswith('c'):
            return self.discount_factor * norm.cdf(self.d1)
        else:
            return self.discount_factor * (norm.cdf(self.d1) - 1)

    def gamma(self):
        return (self.discount_factor * norm.pdf(self.d1)) / (self.F * self.sigma * np.sqrt(self.T))

    def vega(self):
        return self.F * self.discount_factor * norm.pdf(self.d1) * np.sqrt(self.T)

    def theta(self, option_type='call'):
        term1 = -(self.F * self.discount_factor * norm.pdf(self.d1) * self.sigma) / (2 * np.sqrt(self.T))
        if option_type.lower().startswith('c'):
            return term1 + self.r * self.price('call')
        else:
            return term1 + self.r * self.price('put')

    def rho(self, option_type='call'):
        # 對於 Black-76，Rho 定義為對利率 r 的偏微分。
        # 注意：這裡假設 F (期貨價格) 是市場觀察到的，不隨 r 變動 (或者我們只看對折現因子的影響)。
        # 若 F = S * exp((r-q)T)，則 r 的變動也會影響 F。但在 Black-76 中通常將 F 視為獨立輸入。
        return -self.T * self.price(option_type)

class BlackScholes(OptionPricingModel):
    """
    標準 Black-Scholes 模型，適用於歐式現貨選擇權。
    """
    def __init__(self, S, K, T, r, sigma, q=0):
        self.S = float(S)
        self.K = float(K)
        self.T = float(T)
        self.r = float(r)
        self.sigma = float(sigma)
        self.q = float(q)

        if self.T <= 1e-6:
            self.T = 1e-6

        self.d1 = (np.log(self.S / self.K) + (self.r - self.q + 0.5 * self.sigma ** 2) * self.T) / (self.sigma * np.sqrt(self.T))
        self.d2 = self.d1 - self.sigma * np.sqrt(self.T)

    def price(self, option_type='call'):
        if option_type.lower().startswith('c'):
            return self.S * np.exp(-self.q * self.T) * norm.cdf(self.d1) - self.K * np.exp(-self.r * self.T) * norm.cdf(self.d2)
        else:
            return self.K * np.exp(-self.r * self.T) * norm.cdf(-self.d2) - self.S * np.exp(-self.q * self.T) * norm.cdf(-self.d1)

    def delta(self, option_type='call'):
        if option_type.lower().startswith('c'):
            return np.exp(-self.q * self.T) * norm.cdf(self.d1)
        else:
            return np.exp(-self.q * self.T) * (norm.cdf(self.d1) - 1)

    def gamma(self):
        return (np.exp(-self.q * self.T) * norm.pdf(self.d1)) / (self.S * self.sigma * np.sqrt(self.T))

    def vega(self):
        return self.S * np.exp(-self.q * self.T) * norm.pdf(self.d1) * np.sqrt(self.T)

    def theta(self, option_type='call'):
        term1 = -(self.S * np.exp(-self.q * self.T) * norm.pdf(self.d1) * self.sigma) / (2 * np.sqrt(self.T))
        term2_call = self.r * self.K * np.exp(-self.r * self.T) * norm.cdf(self.d2)
        term3_call = -self.q * self.S * np.exp(-self.q * self.T) * norm.cdf(self.d1)

        term2_put = self.r * self.K * np.exp(-self.r * self.T) * norm.cdf(-self.d2)
        term3_put = -self.q * self.S * np.exp(-self.q * self.T) * norm.cdf(-self.d1)

        if option_type.lower().startswith('c'):
            return term1 - term2_call + term3_call # Check signs carefully
            # Standard: -SN'(d1)sigma/2rtT - rKe^-rtN(d2) + qSe^-qtN(d1)
            # Actually let's use the property dV/dt + rS dV/dS + 0.5 sigma^2 S^2 d2V/dS2 = rV
        else:
            return term1 + term2_put - term3_put # Check signs

    def rho(self, option_type='call'):
        if option_type.lower().startswith('c'):
            return self.K * self.T * np.exp(-self.r * self.T) * norm.cdf(self.d2)
        else:
            return -self.K * self.T * np.exp(-self.r * self.T) * norm.cdf(-self.d2)
