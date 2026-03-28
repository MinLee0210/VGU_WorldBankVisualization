"""
World Bank Open Data API client.

Provides `WorldBankDataLoader`, a configurable class that fetches indicator
data for one or more countries from the World Bank REST API and returns
the results as pandas DataFrames.
"""

import logging
import time
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import requests

logger = logging.getLogger(__name__)


class WorldBankDataLoader:
    """Fetches World Bank indicator data and returns it as DataFrames.

    Every piece of configuration (base URL, indicators, countries, date range,
    request parameters) is set through the constructor so nothing is hardcoded
    at module level.

    Example
    -------
    >>> loader = WorldBankDataLoader()
    >>> dfs = loader.fetch_all()          # dict[str, DataFrame]
    >>> us_df = dfs["US"]

    >>> loader = WorldBankDataLoader(
    ...     countries={"US": "USA", "IN": "India"},
    ...     start_year=2000,
    ...     end_year=2025,
    ... )
    >>> dfs = loader.fetch_all(["US"])
    """

    DEFAULT_BASE_URL = "http://api.worldbank.org/v2/"

    DEFAULT_INDICATORS: Dict[str, str] = {
        "SP.POP.TOTL": "Total Population",
        "SP.POP.TOTL.FE.IN": "Female Population",
        "SP.POP.TOTL.MA.IN": "Male Population",
        "SP.DYN.CBRT.IN": "Birth Rate",
        "SP.DYN.CDRT.IN": "Death Rate",
        "SE.COM.DURS": "Compulsory Education Dur.",
        "SL.IND.EMPL.ZS": "Employment in Industry(%)",
        "SL.AGR.EMPL.ZS": "Employment in Agriculture(%)",
        "SL.AGR.EMPL.FE.ZS": "Female Employment in Agriculture(%)",
        "SL.IND.EMPL.FE.ZS": "Female Employment in Industry(%)",
        "SL.UEM.TOTL.ZS": "Unemployment(%)",
        "NY.GDP.MKTP.CD": "GDP in USD",
        "NY.ADJ.NNTY.PC.KD.ZG": "National Income per Capita",
        "NY.GSR.NFCY.CD": "Net income from Abroad",
        "NV.AGR.TOTL.CD": "Agriculture value added(in USD)",
        "EG.USE.ELEC.KH.PC": "Electric Power Consumption(kWH per capita)",
        "EG.FEC.RNEW.ZS": "Renewable Energy Consumption (%)",
        "EG.USE.COMM.FO.ZS": "Fossil Fuel Consumption (%)",
    }

    DEFAULT_COUNTRIES: Dict[str, str] = {
        "US": "USA",
        "IN": "India",
        "CN": "China",
        "JP": "Japan",
        "CA": "Canada",
        "GB": "Great Britain",
        "ZA": "South Africa",
    }

    # -- construction --------------------------------------------------------

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        indicators: Optional[Dict[str, str]] = None,
        countries: Optional[Dict[str, str]] = None,
        start_year: int = 1960,
        end_year: int = 2025,
        per_page: int = 100,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        self.base_url = base_url or self.DEFAULT_BASE_URL
        self.indicators = indicators or dict(self.DEFAULT_INDICATORS)
        self.countries = countries or dict(self.DEFAULT_COUNTRIES)
        self.start_year = start_year
        self.end_year = end_year
        self.per_page = per_page
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    # -- public API ----------------------------------------------------------

    def fetch_indicator_data(
        self,
        country_code: str,
        indicator_code: str,
    ) -> Optional[List[Optional[float]]]:
        """Fetch a single indicator for a single country.

        Returns a list of float values (one per year, most-recent first),
        or ``None`` if the request fails after all retries.
        """
        url = (
            f"{self.base_url}countries/{country_code.lower()}"
            f"/indicators/{indicator_code}"
        )
        params = {
            "format": "json",
            "per_page": str(self.per_page),
            "date": f"{self.start_year}:{self.end_year}",
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.get(url, params=params, timeout=30)
            except requests.RequestException as exc:
                logger.warning(
                    "Request failed (attempt %d/%d) for %s/%s: %s",
                    attempt,
                    self.max_retries,
                    country_code,
                    indicator_code,
                    exc,
                )
                time.sleep(self.retry_delay * attempt)
                continue

            if response.status_code != 200:
                logger.warning(
                    "HTTP %d (attempt %d/%d) for %s/%s",
                    response.status_code,
                    attempt,
                    self.max_retries,
                    country_code,
                    indicator_code,
                )
                time.sleep(self.retry_delay * attempt)
                continue

            body = response.json()

            # The API returns 200 even for errors; the first element may
            # contain a ``message`` key describing the problem.
            if "message" in body[0]:
                logger.warning(
                    "API error (attempt %d/%d) for %s/%s: %s",
                    attempt,
                    self.max_retries,
                    country_code,
                    indicator_code,
                    body[0]["message"],
                )
                time.sleep(self.retry_delay * attempt)
                continue

            # Successful response: extract values.
            if len(body) < 2:
                return []

            values: List[Optional[float]] = []
            for obj in body[1]:
                raw = obj.get("value")
                if raw is None or raw == "":
                    values.append(None)
                else:
                    values.append(float(raw))
            return values

        logger.error(
            "All %d attempts failed for %s/%s",
            self.max_retries,
            country_code,
            indicator_code,
        )
        return None

    def fetch_country_data(self, country_code: str) -> pd.DataFrame:
        """Fetch all configured indicators for *country_code*.

        Returns a DataFrame with one column per indicator, plus ``Year``
        and ``Country`` columns.
        """
        country_name = self.countries.get(country_code, country_code)
        logger.info("Loading data for: %s (%s)", country_name, country_code)

        columns: Dict[str, List] = {}
        n_years: Optional[int] = None

        for code, name in self.indicators.items():
            values = self.fetch_indicator_data(country_code, code)
            if values is None:
                logger.warning(
                    "Skipping indicator %s for %s — all retries failed",
                    name,
                    country_name,
                )
                continue

            # Determine expected row count from the first successful response.
            if n_years is None:
                n_years = len(values)

            columns[name] = values

        if n_years is None:
            logger.error("No data retrieved for %s", country_name)
            return pd.DataFrame()

        # Build the Year column from the actual response length.
        columns["Year"] = list(range(self.end_year, self.end_year - n_years, -1))

        df = pd.DataFrame(
            np.column_stack(list(columns.values())),
            columns=list(columns.keys()),
        )
        df["Country"] = country_name
        return df

    def fetch_all(
        self,
        country_codes: Optional[List[str]] = None,
    ) -> Dict[str, pd.DataFrame]:
        """Fetch data for every configured country (or a subset).

        Parameters
        ----------
        country_codes : list of str, optional
            Country codes to fetch.  Defaults to all codes in
            ``self.countries``.

        Returns
        -------
        dict
            Mapping of country code → DataFrame.
        """
        codes = country_codes or list(self.countries.keys())
        results: Dict[str, pd.DataFrame] = {}
        for code in codes:
            results[code] = self.fetch_country_data(code)
        return results
