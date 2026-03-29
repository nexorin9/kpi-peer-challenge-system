"""
科室信息管理模块
管理科室基础信息和元数据
"""

import csv
from typing import List, Optional, Dict
from pathlib import Path

from .data_models import Department


class DepartmentStore:
    """科室信息内存存储"""

    def __init__(self):
        self._departments: Dict[str, Department] = {}

    def add_department(self, department: Department) -> None:
        """添加科室到存储"""
        errors = department.validate()
        if errors:
            raise ValueError(f"科室信息验证失败: {', '.join(errors)}")
        self._departments[department.dept_id] = department

    def get_department_by_id(self, dept_id: str) -> Optional[Department]:
        """根据科室ID获取科室信息"""
        return self._departments.get(dept_id)

    def get_department_by_name(self, name: str) -> Optional[Department]:
        """根据科室名称获取科室信息"""
        for dept in self._departments.values():
            if dept.name == name:
                return dept
        return None

    def get_all_departments(self) -> List[Department]:
        """获取所有科室列表"""
        return list(self._departments.values())

    def clear(self) -> None:
        """清空存储"""
        self._departments.clear()

    def __len__(self) -> int:
        return len(self._departments)

    def __contains__(self, dept_id: str) -> bool:
        return dept_id in self._departments


def load_departments_from_csv(csv_path: str) -> List[Department]:
    """
    从CSV文件加载科室信息

    Args:
        csv_path: CSV文件路径

    Returns:
        科室对象列表

    CSV格式：
    dept_id,name,bed_count,staff_count
    D001,内科,50,25
    """
    departments = []

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                dept_id = row.get('dept_id', '').strip()
                name = row.get('name', '').strip()
                bed_count = int(row.get('bed_count', 0) or 0)
                staff_count = int(row.get('staff_count', 0) or 0)

                dept = Department(
                    dept_id=dept_id,
                    name=name,
                    bed_count=bed_count,
                    staff_count=staff_count
                )

                errors = dept.validate()
                if errors:
                    print(f"警告：科室 {dept_id} 验证失败: {', '.join(errors)}，跳过")
                    continue

                departments.append(dept)
            except ValueError as e:
                print(f"警告：解析科室行失败: {row}，错误: {e}，跳过")
                continue

    return departments


def load_departments_to_store(csv_path: str, store: Optional[DepartmentStore] = None) -> DepartmentStore:
    """
    从CSV文件加载科室信息到Store

    Args:
        csv_path: CSV文件路径
        store: 可选的DepartmentStore实例，不提供则创建新的

    Returns:
        填充后的DepartmentStore
    """
    if store is None:
        store = DepartmentStore()

    departments = load_departments_from_csv(csv_path)
    for dept in departments:
        store.add_department(dept)

    return store


def save_departments_to_csv(departments: List[Department], csv_path: str) -> None:
    """
    将科室信息保存到CSV文件

    Args:
        departments: 科室对象列表
        csv_path: CSV文件路径
    """
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['dept_id', 'name', 'bed_count', 'staff_count'])
        writer.writeheader()
        for dept in departments:
            writer.writerow(dept.to_dict())
