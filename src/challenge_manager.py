"""
挑战管理模块
管理挑战的发起、回应和历史记录
"""

import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict
from pathlib import Path

from .data_models import Challenge, ChallengeResponse


class ChallengeStore:
    """挑战记录内存存储"""

    def __init__(self):
        self._challenges: Dict[str, Challenge] = {}

    def _generate_challenge_id(self) -> str:
        """生成唯一的挑战ID"""
        return f"CH{uuid.uuid4().hex[:8].upper()}"

    def create_challenge(
        self,
        initiator_dept: str,
        target_dept: str,
        kpi_name: str,
        reason: str,
        evidence: Optional[str] = None
    ) -> Challenge:
        """
        创建新的挑战

        Args:
            initiator_dept: 发起科室ID
            target_dept: 目标科室ID
            kpi_name: 挑战的KPI指标名称
            reason: 挑战原因
            evidence: 证据/依据（可选）

        Returns:
            Challenge: 创建的挑战记录
        """
        if initiator_dept == target_dept:
            raise ValueError("不能向自身发起挑战")

        full_reason = reason
        if evidence:
            full_reason = f"{reason}\n\n证据：{evidence}"

        challenge = Challenge(
            challenge_id=self._generate_challenge_id(),
            initiator_dept=initiator_dept,
            target_dept=target_dept,
            kpi_name=kpi_name,
            reason=full_reason,
            challenge_time=datetime.now(),
            response=None,
            resolution=None,
            verdict="pending"
        )

        errors = challenge.validate()
        if errors:
            raise ValueError(f"挑战记录验证失败：{', '.join(errors)}")

        self._challenges[challenge.challenge_id] = challenge
        return challenge

    def respond_to_challenge(
        self,
        challenge_id: str,
        response_content: str,
        responder_dept: Optional[str] = None
    ) -> bool:
        """
        回应挑战

        Args:
            challenge_id: 挑战ID
            response_content: 回应内容
            responder_dept: 回应科室（可选，默认使用目标科室）

        Returns:
            bool: 是否成功
        """
        challenge = self._challenges.get(challenge_id)
        if not challenge:
            return False

        if not challenge.is_pending():
            return False

        if responder_dept is None:
            responder_dept = challenge.target_dept

        if responder_dept != challenge.target_dept:
            return False

        challenge.response = ChallengeResponse(
            responder_dept=responder_dept,
            content=response_content,
            response_time=datetime.now()
        )
        return True

    def resolve_challenge(
        self,
        challenge_id: str,
        resolution: str,
        verdict: str
    ) -> bool:
        """
        仲裁挑战

        Args:
            challenge_id: 挑战ID
            resolution: 仲裁说明
            verdict: 裁决结果（upheld/rejected/withdrawn）

        Returns:
            bool: 是否成功
        """
        if verdict not in ("upheld", "rejected", "withdrawn"):
            return False

        challenge = self._challenges.get(challenge_id)
        if not challenge:
            return False

        challenge.resolution = resolution
        challenge.verdict = verdict
        return True

    def get_challenge_by_id(self, challenge_id: str) -> Optional[Challenge]:
        """根据ID获取挑战"""
        return self._challenges.get(challenge_id)

    def get_challenges_by_department(self, dept_id: str) -> List[Challenge]:
        """
        获取某科室发起和接收的所有挑战

        Args:
            dept_id: 科室ID

        Returns:
            List[Challenge]: 挑战列表
        """
        result = []
        for challenge in self._challenges.values():
            if challenge.initiator_dept == dept_id or challenge.target_dept == dept_id:
                result.append(challenge)
        return sorted(result, key=lambda c: c.challenge_time, reverse=True)

    def get_pending_challenges(self) -> List[Challenge]:
        """获取所有待处理的挑战"""
        return [
            c for c in self._challenges.values()
            if c.is_pending()
        ]

    def get_challenge_history(self) -> List[Challenge]:
        """获取所有挑战历史"""
        return sorted(
            self._challenges.values(),
            key=lambda c: c.challenge_time,
            reverse=True
        )

    def get_initiated_challenges(self, dept_id: str) -> List[Challenge]:
        """获取某科室发起的挑战"""
        return [
            c for c in self._challenges.values()
            if c.initiator_dept == dept_id
        ]

    def get_received_challenges(self, dept_id: str) -> List[Challenge]:
        """获取某科室接收的挑战"""
        return [
            c for c in self._challenges.values()
            if c.target_dept == dept_id
        ]

    def get_challenge_statistics(self) -> Dict[str, Dict]:
        """获取挑战统计数据"""
        stats = {
            "total": len(self._challenges),
            "pending": 0,
            "upheld": 0,
            "rejected": 0,
            "withdrawn": 0,
            "by_department": {}
        }

        for challenge in self._challenges.values():
            if challenge.verdict == "pending":
                stats["pending"] += 1
            elif challenge.verdict == "upheld":
                stats["upheld"] += 1
            elif challenge.verdict == "rejected":
                stats["rejected"] += 1
            elif challenge.verdict == "withdrawn":
                stats["withdrawn"] += 1

            for dept_id in [challenge.initiator_dept, challenge.target_dept]:
                if dept_id not in stats["by_department"]:
                    stats["by_department"][dept_id] = {
                        "initiated": 0,
                        "received": 0
                    }
                if dept_id == challenge.initiator_dept:
                    stats["by_department"][dept_id]["initiated"] += 1
                if dept_id == challenge.target_dept:
                    stats["by_department"][dept_id]["received"] += 1

        return stats

    def save_challenges_to_json(self, json_path: str) -> bool:
        """
        保存挑战记录到JSON文件

        Args:
            json_path: JSON文件路径

        Returns:
            bool: 是否成功
        """
        try:
            data = [c.to_dict() for c in self._challenges.values()]
            Path(json_path).parent.mkdir(parents=True, exist_ok=True)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存挑战记录失败：{e}")
            return False

    def load_challenges_from_json(self, json_path: str) -> List[Challenge]:
        """
        从JSON文件加载挑战记录

        Args:
            json_path: JSON文件路径

        Returns:
            List[Challenge]: 加载的挑战列表
        """
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            challenges = []
            for item in data:
                challenge = Challenge.from_dict(item)
                self._challenges[challenge.challenge_id] = challenge
                challenges.append(challenge)

            return challenges
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"加载挑战记录失败：{e}")
            return []

    def clear(self):
        """清空所有挑战记录"""
        self._challenges.clear()


# 全局单例实例
_challenge_store: Optional[ChallengeStore] = None


def get_challenge_store() -> ChallengeStore:
    """获取全局挑战存储实例"""
    global _challenge_store
    if _challenge_store is None:
        _challenge_store = ChallengeStore()
    return _challenge_store


def reset_challenge_store():
    """重置全局挑战存储（用于测试）"""
    global _challenge_store
    if _challenge_store:
        _challenge_store.clear()
    _challenge_store = None