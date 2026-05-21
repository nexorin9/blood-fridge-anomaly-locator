"""Prompt templates for LLM-based blood bag relocation suggestions.

Generates Chinese-language relocation recommendations for blood bank staff
based on Bayesian localization results and EWMA alert status.
"""

from typing import List, Dict, Any


# Blood type text mapping
BLOOD_TYPE_TEXT = {
    "A": "A型",
    "B": "B型",
    "AB": "AB型",
    "O": "O型",
}


def format_blood_bag_info(bag: Dict[str, Any]) -> str:
    """Format a single blood bag's information for the prompt.

    Args:
        bag: Blood bag dict with bag_id, blood_type, rh_factor, collection_time, etc.

    Returns:
        Formatted string with blood bag details
    """
    blood_type = bag.get("blood_type", "未知")
    rh_factor = bag.get("rh_factor", "未知")
    collection_time = bag.get("collection_time", "未知")

    blood_type_text = BLOOD_TYPE_TEXT.get(blood_type, blood_type)
    rh_text = "Rh阳性" if rh_factor == "+" else "Rh阴性" if rh_factor == "-" else f"Rh{ rh_factor}"

    return (
        f"  - 血袋编号: {bag.get('bag_id', 'N/A')}\n"
        f"    血型: {blood_type_text}{rh_text}\n"
        f"    采集时间: {collection_time}\n"
        f"    当前冰箱: {bag.get('fridge_id', 'N/A')}号冰箱 {bag.get('position', 'N/A')}"
    )


def format_fridge_status(fridge_id: int, alert_level: str, current_temp: float = None,
                         baseline_temp: float = None) -> str:
    """Format refrigerator status for the prompt.

    Args:
        fridge_id: Refrigerator ID
        alert_level: Current alert level
        current_temp: Current temperature (optional)
        baseline_temp: Baseline temperature (optional)

    Returns:
        Formatted string with fridge status
    """
    status_map = {
        "normal": "正常",
        "attention": "注意",
        "warning": "警告",
        "danger": "危险",
    }
    status_text = status_map.get(alert_level, alert_level)

    temp_info = ""
    if current_temp is not None and baseline_temp is not None:
        temp_info = f", 当前温度: {current_temp:.2f}°C (基线: {baseline_temp:.2f}°C)"

    return f"{fridge_id}号冰箱 [告警级别: {status_text}{temp_info}]"


def format_relocation_context(localization_results: List[Dict[str, Any]],
                              alert_fridges: List[int],
                              all_fridges_status: Dict[int, str]) -> str:
    """Format the complete relocation context for the prompt.

    Args:
        localization_results: List of bag posterior results (sorted by probability)
        alert_fridges: List of fridge IDs with active alerts
        all_fridges_status: Dict mapping fridge_id to alert_level

    Returns:
        Formatted context string for the prompt
    """
    lines = []

    # Alert fridges section
    if alert_fridges:
        lines.append("【异常冰箱】")
        for fid in alert_fridges:
            status = all_fridges_status.get(fid, "normal")
            lines.append(format_fridge_status(fid, status))
        lines.append("")

    # Top suspicious bags
    lines.append("【可疑血袋】(按后验概率降序)")
    if localization_results:
        for i, bag_result in enumerate(localization_results[:10], 1):
            bag_info = {
                "bag_id": bag_result.get("bag_id", "N/A"),
                "blood_type": bag_result.get("blood_type", "未知"),
                "rh_factor": bag_result.get("rh_factor", "?"),
                "collection_time": bag_result.get("collection_time", "未知"),
                "fridge_id": bag_result.get("fridge_id", "N/A"),
                "position": bag_result.get("position", "N/A"),
            }
            lines.append(f"{i}. {format_blood_bag_info(bag_info)}")
            lines.append(f"   后验概率: {bag_result.get('posterior_prob', 0):.2%}, "
                        f"风险等级: {bag_result.get('risk_level', '未知')}")
    else:
        lines.append("  无")

    return "\n".join(lines)


# Main prompt template for relocation suggestions
RELOCATION_PROMPT_TEMPLATE = """你是输血科的智能助理，负责生成血袋调拨建议。

## 场景
输血科冰箱温度监控系统检测到温度异常，需要你生成调拨建议，帮助工作人员：
1. 定位最可能引起温度异常的血袋
2. 决定是否需要调拨血袋到其他冰箱
3. 制定安全的调拨操作步骤

## 当前状态
{context}

## 调拨建议要求
请生成中文调拨建议，包含以下部分：

### 一、异常摘要
简述当前温度异常情况（哪些冰箱告警、异常程度）

### 二、可疑血袋分析
对后验概率最高的前3袋血进行简要分析，说明为什么这些血袋最可疑

### 三、调拨建议
如果需要调拨，请明确：
- 建议调往的目标冰箱（优先选择告警级别为normal的冰箱）
- 操作优先级（紧急程度）
- 需要的操作步骤

### 四、注意事项
- 温度敏感血袋的特殊处理
- 操作过程中的安全提醒
- 需要人工复核的环节

### 五、建议操作时间
- 紧急程度评估
- 建议完成时间

## 输出格式
请使用清晰的分级标题， actionable的建议用**加粗**标注关键操作。
"""


def build_relocation_prompt(localization_results: List[Dict[str, Any]],
                           alert_fridges: List[int],
                           all_fridges_status: Dict[int, str],
                           additional_context: str = None) -> str:
    """Build the full relocation prompt with formatted context.

    Args:
        localization_results: Bayesian localization results
        alert_fridges: List of alerting fridge IDs
        all_fridges_status: Status of all fridges
        additional_context: Optional additional context to include

    Returns:
        Complete prompt string for LLM
    """
    context = format_relocation_context(
        localization_results,
        alert_fridges,
        all_fridges_status
    )

    if additional_context:
        context = f"{context}\n\n## 补充信息\n{additional_context}"

    return RELOCATION_PROMPT_TEMPLATE.format(context=context)