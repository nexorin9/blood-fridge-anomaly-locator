"""LLM API integration for blood bag relocation suggestion generation.

Supports streaming/non-streaming output with fallback to template-based
suggestions when API is unavailable.
"""

import os
import logging
from typing import List, Dict, Any, Optional, Callable

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from .prompt_templates import build_relocation_prompt

logger = logging.getLogger(__name__)


# Fallback template-based suggestions when API is unavailable
FALLBACK_SUGGESTIONS = {
    "danger": """## 紧急调拨建议

### 一、异常摘要
检测到冰箱温度严重异常，当前处于危险级别，需要立即处理。

### 二、可疑血袋分析
建议立即核查以下操作：
1. **检查冰箱门是否关严**
2. **确认血袋放置位置是否正确**
3. **检查冰箱制冷系统是否正常运行**

### 三、调拨建议
**紧急程度：立即处理**

建议将以下血袋转存至正常冰箱：
- 后验概率 > 50% 的可疑血袋优先转存
- 转存时使用专用保温箱，保持2-8°C

### 四、注意事项
- 转存过程不宜超过30分钟
- 全程监控血袋温度
- 做好转存记录

### 五、建议操作时间
**立即执行**，建议在1小时内完成核查和必要调拨。
""",
    "warning": """## 调拨建议

### 一、异常摘要
检测到冰箱温度异常升高，当前处于警告级别。

### 二、可疑血袋分析
建议进行以下检查：
1. 检查近期是否有血袋新放入
2. 确认冰箱门关闭状态
3. 检查冰箱通风口是否堵塞

### 三、调拨建议
**紧急程度：2小时内处理**

建议：
- 加强温度监控频率（每30分钟一次）
- 如温度持续上升，再考虑转存血袋

### 四、注意事项
- 不要盲目转存所有血袋
- 优先转存高风险血袋

### 五、建议操作时间
2小时内完成检查和评估。
""",
    "attention": """## 调拨建议

### 一、异常摘要
检测到冰箱温度轻微波动，建议关注。

### 二、可疑血袋分析
当前不需要立即调拨，建议：
1. 持续监控温度变化
2. 记录温度曲线

### 三、调拨建议
**紧急程度：观察**

暂不需调拨，保持现有监控频率。

### 四、注意事项
- 如温度持续上升再考虑调拨

### 五、建议操作时间
4小时内复查。
""",
    "normal": """## 当前状态：冰箱运行正常

所有冰箱温度在正常范围内，暂无调拨建议。

建议保持常规监控频率。
"""
}


class LLMRelocationGenerator:
    """Generates blood bag relocation suggestions using LLM API.

    Falls back to template-based suggestions when API is unavailable.
    """

    def __init__(self, api_key: Optional[str] = None,
                 model: str = "gpt-4o-mini",
                 base_url: Optional[str] = None,
                 temperature: float = 0.7,
                 max_tokens: int = 2000):
        """Initialize LLM generator.

        Args:
            api_key: OpenAI API key (reads from OPENAI_API_KEY env if None)
            model: Model to use (default: gpt-4o-mini)
            base_url: Optional custom base URL for API
            temperature: Sampling temperature (0-2, default 0.7)
            max_tokens: Maximum response tokens
        """
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        # Get API key from env if not provided
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")

        if self.api_key and OpenAI:
            self.client = OpenAI(api_key=self.api_key, base_url=base_url)
        else:
            self.client = None
            if self.api_key:
                logger.warning("openai package not installed, falling back to template suggestions")
            else:
                logger.info("No OpenAI API key found, using template-based suggestions")

    def _get_fallback_suggestion(self, alert_level: str) -> str:
        """Get template-based fallback suggestion.

        Args:
            alert_level: Current alert level (danger, warning, attention, normal)

        Returns:
            Template-based suggestion string
        """
        return FALLBACK_SUGGESTIONS.get(alert_level, FALLBACK_SUGGESTIONS["attention"])

    def _select_highest_alert(self, all_fridges_status: Dict[int, str]) -> str:
        """Select the highest alert level from all fridges.

        Args:
            all_fridges_status: Dict mapping fridge_id to alert_level

        Returns:
            Highest alert level
        """
        alert_order = ["normal", "attention", "warning", "danger"]
        status_values = list(all_fridges_status.values())

        highest = "normal"
        for status in status_values:
            if status in alert_order:
                idx = alert_order.index(status)
                if idx > alert_order.index(highest):
                    highest = status
        return highest

    def generate_suggestion(
        self,
        localization_results: List[Dict[str, Any]],
        alert_fridges: List[int],
        all_fridges_status: Dict[int, str],
        additional_context: Optional[str] = None,
        stream_callback: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Generate relocation suggestion.

        Args:
            localization_results: Bayesian localization results (list of dicts with
                                 bag_id, fridge_id, posterior_prob, risk_level, etc.)
            alert_fridges: List of fridge IDs with active alerts
            all_fridges_status: Dict mapping fridge_id to alert_level
            additional_context: Optional additional context string
            stream_callback: Optional callback for streaming response chunks

        Returns:
            Relocation suggestion string
        """
        # Check if we have API access
        if not self.client:
            # Use fallback based on highest alert level
            highest_alert = self._select_highest_alert(all_fridges_status)
            return self._get_fallback_suggestion(highest_alert)

        # Build prompt
        prompt = build_relocation_prompt(
            localization_results,
            alert_fridges,
            all_fridges_status,
            additional_context
        )

        try:
            if stream_callback:
                # Streaming response
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "你是一个专业的输血科智能助理，负责生成血袋调拨建议。"
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    stream=True,
                )

                full_response = ""
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        full_response += content
                        stream_callback(content)
                return full_response
            else:
                # Non-streaming response
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "你是一个专业的输血科智能助理，负责生成血袋调拨建议。"
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                )
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            # Fallback to template on error
            highest_alert = self._select_highest_alert(all_fridges_status)
            return self._get_fallback_suggestion(highest_alert)

    def generate_from_template(
        self,
        localization_results: List[Dict[str, Any]],
        alert_fridges: List[int],
        all_fridges_status: Dict[int, str],
    ) -> str:
        """Generate suggestion using only template (no API).

        Args:
            localization_results: Bayesian localization results
            alert_fridges: List of alerting fridge IDs
            all_fridges_status: Status of all fridges

        Returns:
            Template-based suggestion string
        """
        highest_alert = self._select_highest_alert(all_fridges_status)
        return self._get_fallback_suggestion(highest_alert)