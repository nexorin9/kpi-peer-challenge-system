"""
数据模型定义
包含科室、KPI指标、挑战记录等核心数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
import re


@dataclass
class Department:
    """科室信息"""
    dept_id: str
    name: str
    bed_count: int = 0
    staff_count: int = 0

    def validate(self) -> List[str]:
        """验证科室信息，返回错误列表"""
        errors = []
        if not self.dept_id or not self.dept_id.strip():
            errors.append("科室ID不能为空")
        if not self.name or not self.name.strip():
            errors.append("科室名称不能为空")
        if self.bed_count < 0:
            errors.append("床位数不能为负数")
        if self.staff_count < 0:
            errors.append("职工数不能为负数")
        return errors

    def to_dict(self) -> dict:
        return {
            "dept_id": self.dept_id,
            "name": self.name,
            "bed_count": self.bed_count,
            "staff_count": self.staff_count
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Department":
        return cls(
            dept_id=data.get("dept_id", ""),
            name=data.get("name", ""),
            bed_count=data.get("bed_count", 0),
            staff_count=data.get("staff_count", 0)
        )


@dataclass
class KPIRecord:
    """KPI指标记录"""
    dept_id: str
    kpi_name: str
    value: float
    unit: str
    time_period: str

    def validate(self) -> List[str]:
        """验证KPI记录，返回错误列表"""
        errors = []
        if not self.dept_id or not self.dept_id.strip():
            errors.append("科室ID不能为空")
        if not self.kpi_name or not self.kpi_name.strip():
            errors.append("指标名称不能为空")
        if not self.unit or not self.unit.strip():
            errors.append("单位不能为空字符串")
        if not self.time_period or not self.time_period.strip():
            errors.append("时间周期不能为空")
        # 数值范围检查（某些指标允许负数如满意率变化值）
        if self.value is None:
            errors.append("指标值不能为空")
        return errors

    def to_dict(self) -> dict:
        return {
            "dept_id": self.dept_id,
            "kpi_name": self.kpi_name,
            "value": self.value,
            "unit": self.unit,
            "time_period": self.time_period
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KPIRecord":
        return cls(
            dept_id=data.get("dept_id", ""),
            kpi_name=data.get("kpi_name", ""),
            value=float(data.get("value", 0)),
            unit=data.get("unit", ""),
            time_period=data.get("time_period", "")
        )


@dataclass
class ChallengeResponse:
    """挑战回应"""
    responder_dept: str
    content: str
    response_time: datetime = field(default_factory=datetime.now)

    def validate(self) -> List[str]:
        errors = []
        if not self.responder_dept or not self.responder_dept.strip():
            errors.append("回应科室不能为空")
        if not self.content or not self.content.strip():
            errors.append("回应内容不能为空")
        return errors

    def to_dict(self) -> dict:
        return {
            "responder_dept": self.responder_dept,
            "content": self.content,
            "response_time": self.response_time.isoformat()
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChallengeResponse":
        response_time = data.get("response_time")
        if isinstance(response_time, str):
            response_time = datetime.fromisoformat(response_time)
        elif response_time is None:
            response_time = datetime.now()
        return cls(
            responder_dept=data.get("responder_dept", ""),
            content=data.get("content", ""),
            response_time=response_time
        )


@dataclass
class Challenge:
    """挑战记录"""
    challenge_id: str
    initiator_dept: str
    target_dept: str
    kpi_name: str
    reason: str
    challenge_time: datetime = field(default_factory=datetime.now)
    response: Optional[ChallengeResponse] = None
    resolution: Optional[str] = None
    verdict: Optional[str] = None  # upheld/rejected/withdrawn

    def validate(self) -> List[str]:
        """验证挑战记录，返回错误列表"""
        errors = []
        if not self.challenge_id or not self.challenge_id.strip():
            errors.append("挑战ID不能为空")
        if not self.initiator_dept or not self.initiator_dept.strip():
            errors.append("发起科室不能为空")
        if not self.target_dept or not self.target_dept.strip():
            errors.append("目标科室不能为空")
        if not self.kpi_name or not self.kpi_name.strip():
            errors.append("挑战指标不能为空")
        if not self.reason or not self.reason.strip():
            errors.append("挑战原因不能为空")
        if self.verdict and self.verdict not in ("upheld", "rejected", "withdrawn", "pending"):
            errors.append("仲裁结果必须是 upheld/rejected/withdrawn/pending 之一")
        if self.response:
            errors.extend(self.response.validate())
        return errors

    def to_dict(self) -> dict:
        result = {
            "challenge_id": self.challenge_id,
            "initiator_dept": self.initiator_dept,
            "target_dept": self.target_dept,
            "kpi_name": self.kpi_name,
            "reason": self.reason,
            "challenge_time": self.challenge_time.isoformat(),
            "response": self.response.to_dict() if self.response else None,
            "resolution": self.resolution,
            "verdict": self.verdict
        }
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "Challenge":
        challenge_time = data.get("challenge_time")
        if isinstance(challenge_time, str):
            challenge_time = datetime.fromisoformat(challenge_time)
        elif challenge_time is None:
            challenge_time = datetime.now()

        response = None
        if data.get("response"):
            response = ChallengeResponse.from_dict(data["response"])

        return cls(
            challenge_id=data.get("challenge_id", ""),
            initiator_dept=data.get("initiator_dept", ""),
            target_dept=data.get("target_dept", ""),
            kpi_name=data.get("kpi_name", ""),
            reason=data.get("reason", ""),
            challenge_time=challenge_time,
            response=response,
            resolution=data.get("resolution"),
            verdict=data.get("verdict")
        )

    def is_pending(self) -> bool:
        return self.verdict is None or self.verdict == "pending"

    def is_resolved(self) -> bool:
        return self.verdict in ("upheld", "rejected", "withdrawn")


def validate_kpi_value_range(kpi_name: str, value: float, unit: str) -> List[str]:
    """
    根据指标类型检查值是否在合理范围内
    返回错误列表，空列表表示通过
    """
    errors = []

    # 百分比类指标（0-100）
    percent_kpis = ["药占比", "耗占比", "满意率", "归档率", "危急值报告率", "院内感染率"]
    if kpi_name in percent_kpis:
        if not (0 <= value <= 100):
            errors.append(f"{kpi_name}的值应在0-100之间，当前值：{value}{unit}")

    # 比率类指标（可能大于100，如床位使用率）
    rate_kpis = ["床位使用率", "床位周转次数"]
    if kpi_name in rate_kpis:
        if value < 0:
            errors.append(f"{kpi_name}的值不能为负数，当前值：{value}{unit}")

    # 天数类指标
    day_kpis = ["平均住院日", "术前平均住院日"]
    if kpi_name in day_kpis:
        if value < 0:
            errors.append(f"{kpi_name}的值不能为负数，当前值：{value}{unit}")

    # 费用类指标（元）
    cost_kpis = ["平均费用"]
    if kpi_name in cost_kpis:
        if value < 0:
            errors.append(f"{kpi_name}不能为负数，当前值：{value}{unit}")

    return errors
