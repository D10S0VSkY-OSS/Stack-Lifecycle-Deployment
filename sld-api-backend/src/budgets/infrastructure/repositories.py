# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy.orm import Session

import src.budgets.infrastructure.models as models


def get_budget_by_squad(db: Session, squad: str):
    return db.query(models.Budget).filter(models.Budget.squad == squad).first()
