# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel

from src.cost_recommendations.domain.advice import AccountAdvice


class AccountAdviceOut(BaseModel):
    account_id: str
    account_name: str
    provider: str
    advice: dict
    error: str | None = None

    @classmethod
    def of(cls, found: AccountAdvice) -> AccountAdviceOut:
        return cls(**found.__dict__)


class RecommendationsOut(BaseModel):
    items: list[AccountAdviceOut]
