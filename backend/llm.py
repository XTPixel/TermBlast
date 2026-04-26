"""
TermBlast - LLM API 调用模块
支持多种 Provider：OpenAI, Anthropic, DeepSeek, MiniMax, 硅基流动, Groq, 通义千问, 智谱 AI, Ollama
"""
import json
import re
import requests
from typing import List, Dict, Optional, Any


class LLMClient:
    """统一 LLM 客户端"""

    # Provider 默认配置
    PROVIDER_DEFAULTS = {
        "openai": {
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o"
        },
        "anthropic": {
            "base_url": "https://api.anthropic.com/v1",
            "model": "claude-3-5-sonnet-20241022"
        },
        "deepseek": {
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat"
        },
        "minimax": {
            "base_url": "https://api.minimax.chat/v1",
            "model": "MiniMax-Text-01"
        },
        "siliconflow": {
            "base_url": "https://api.siliconflow.cn/v1",
            "model": "Qwen/Qwen2.5-7B-Instruct"
        },
        "groq": {
            "base_url": "https://api.groq.com/openai/v1",
            "model": "llama-3.1-70b-versatile"
        },
        "qwen": {
            "base_url": "https://dashscope.aliyuncs.com/api/v1",
            "model": "qwen-plus"
        },
        "zhipu": {
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "model": "glm-4"
        },
        "ollama": {
            "base_url": "http://localhost:11434/v1",
            "model": "llama3"
        }
    }

    def __init__(self, config: dict):
        """
        初始化 LLM 客户端

        config = {
            "provider": "deepseek",
            "api_key": "sk-xxx",
            "base_url": "https://api.deepseek.com/v1",  # 可选
            "model": "deepseek-chat",  # 可选
            "extra_params": {"temperature": 0.7, "max_tokens": 2048}  # 可选
        }
        """
        self.provider = config.get("provider", "")
        self.api_key = config.get("api_key", "")
        self.base_url = config.get("base_url") or self.PROVIDER_DEFAULTS.get(self.provider, {}).get("base_url", "")
        self.model = config.get("model") or self.PROVIDER_DEFAULTS.get(self.provider, {}).get("model", "")

        # 解析额外参数
        extra_params = config.get("extra_params", "{}")
        if isinstance(extra_params, str):
            try:
                self.extra_params = json.loads(extra_params)
            except:
                self.extra_params = {}
        else:
            self.extra_params = extra_params or {}

        self.extra_params.setdefault("temperature", 0.7)
        self.extra_params.setdefault("max_tokens", 2048)

    def chat(self, messages: List[Dict[str, str]], max_tokens: int = None) -> str:
        """
        统一的 chat 接口

        messages = [
            {"role": "system", "content": "..."},
            {"role": "user", "content": "..."}
        ]

        返回 LLM 生成的文本内容
        """
        if max_tokens is None:
            max_tokens = self.extra_params.get("max_tokens", 2048)

        if self.provider == "openai":
            return self._call_openai(messages, max_tokens)
        elif self.provider == "anthropic":
            return self._call_anthropic(messages, max_tokens)
        elif self.provider == "deepseek":
            return self._call_deepseek(messages, max_tokens)
        elif self.provider == "minimax":
            return self._call_minimax(messages, max_tokens)
        elif self.provider == "siliconflow":
            return self._call_siliconflow(messages, max_tokens)
        elif self.provider == "groq":
            return self._call_groq(messages, max_tokens)
        elif self.provider == "qwen":
            return self._call_qwen(messages, max_tokens)
        elif self.provider == "zhipu":
            return self._call_zhipu(messages, max_tokens)
        elif self.provider == "ollama":
            return self._call_ollama(messages, max_tokens)
        else:
            # 默认使用 OpenAI 兼容接口
            return self._call_openai(messages, max_tokens)

    def _call_openai(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 OpenAI 兼容 API"""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": self.extra_params.get("temperature", 0.7)
        }

        response = requests.post(url, headers=headers, json=data, timeout=300)
        response.raise_for_status()

        result = response.json()
        return result["choices"][0]["message"]["content"]

    def _call_anthropic(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 Anthropic API"""
        url = f"{self.base_url}/messages"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }

        # 分离 system 和 user messages
        system_content = ""
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_content = msg["content"]
            else:
                user_messages.append(msg)

        data = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": self.extra_params.get("temperature", 0.7),
            "system": system_content,
            "messages": [{"role": m["role"], "content": m["content"]} for m in user_messages]
        }

        response = requests.post(url, headers=headers, json=data, timeout=300)
        response.raise_for_status()

        result = response.json()
        return result["content"][0]["text"]

    def _call_deepseek(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 DeepSeek API（OpenAI 兼容）"""
        return self._call_openai(messages, max_tokens)

    def _call_minimax(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 MiniMax API"""
        url = f"{self.base_url}/text/chatcompletion_v2"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # MiniMax 使用 group_id 而不是 model
        data = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": self.extra_params.get("temperature", 0.7)
        }

        response = requests.post(url, headers=headers, json=data, timeout=300)
        response.raise_for_status()

        result = response.json()
        return result["choices"][0]["message"]["content"]

    def _call_siliconflow(self, messages: List[Dict], max_tokens: int) -> str:
        """调用硅基流动 API（OpenAI 兼容）"""
        return self._call_openai(messages, max_tokens)

    def _call_groq(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 Groq API（OpenAI 兼容）"""
        return self._call_openai(messages, max_tokens)

    def _call_qwen(self, messages: List[Dict], max_tokens: int) -> str:
        """调用通义千问 API"""
        url = f"{self.base_url}/services/aigc/text-generation/text-generation"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # 合并所有消息为单一文本
        content = ""
        for msg in messages:
            role = msg.get("role", "user")
            if role == "system":
                content += f"System: {msg['content']}\n\n"
            else:
                content += f"User: {msg['content']}\n\n"

        data = {
            "model": self.model,
            "input": {"prompt": content},
            "parameters": {
                "max_tokens": max_tokens,
                "temperature": self.extra_params.get("temperature", 0.7)
            }
        }

        response = requests.post(url, headers=headers, json=data, timeout=300)
        response.raise_for_status()

        result = response.json()
        return result["output"]["text"]

    def _call_zhipu(self, messages: List[Dict], max_tokens: int) -> str:
        """调用智谱 AI API（OpenAI 兼容）"""
        return self._call_openai(messages, max_tokens)

    def _call_ollama(self, messages: List[Dict], max_tokens: int) -> str:
        """调用 Ollama 本地 API（OpenAI 兼容）"""
        return self._call_openai(messages, max_tokens)


def extract_terms_with_llm(paper_text: str, llm_config: dict) -> dict:
    """
    使用 LLM 从论文文本中提取术语

    返回格式：
    {
        "terms": [
            {
                "title_en": "...",
                "title_zh": "...",
                "definition": "...",
                "examples": ["..."],
                "collocations": ["..."],
                "synonyms": ["..."],
                "tags": ["..."],
                "source_paper": "...",
                "perspective": "...",
                "related_terms": ["..."]
            }
        ]
    }
    """
    client = LLMClient(llm_config)

    system_prompt = """你是一位专业的学术术语分析师，擅长从学术论文中提取高质量的术语和表达。
请从用户提供的论文文本中提取信息，保持学术严谨性。

分析要求：
1. 优先提取【研究背景】、【引言】、【结论】部分的术语（术语密度最高）
2. 识别并保留核心公式 LaTeX 作为术语定义的一部分
3. 过滤掉【参考文献】部分的术语（无新增语义信息）
4. 对同一术语在不同论文中的不同侧重点，记录为"视角变体"

返回格式：
{
  "terms": [
    {
      "title_en": "英文术语（精确）",
      "title_zh": "中文翻译（精确）",
      "definition": "学术定义（含公式 LaTeX 源码）",
      "examples": ["原文例句（保留完整，带出处）"],
      "collocations": ["学术搭配（高频短语）"],
      "synonyms": ["同一概念的其他英文表述"],
      "tags": ["核心概念", "检测方法", ...],
      "source_paper": "论文标题",
      "perspective": "该术语在此论文中的侧重点（可选）",
      "related_terms": ["关联术语列表"]
    }
  ]
}

请返回纯 JSON，不要包含 markdown 代码块或其他解释文字。"""

    user_prompt = f"""请分析以下论文文本，提取所有相关术语。

论文文本：
{paper_text}

请返回纯 JSON，不要包含 markdown 代码块或其他解释文字。"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    try:
        response = client.chat(messages, max_tokens=16384)

        # 尝试解析 JSON
        # 处理可能存在的 markdown 代码块
        response = response.strip()
        if response.startswith("```"):
            response = response.split("```")[1]
            if response.startswith("json"):
                response = response[4:]
            response = response.strip()

        result = json.loads(response)
        return result

    except json.JSONDecodeError as e:
        # JSON 解析失败，尝试修复截断的 JSON
        print(f"JSON 解析失败: {e}")
        print(f"原始响应长度: {len(response)}")
        print(f"错误位置: {e.pos}")

        # 尝试修复截断的 JSON
        fixed_response = _fix_truncated_json(response, e)
        if fixed_response:
            try:
                result = json.loads(fixed_response)
                print("成功修复截断的 JSON")
                return result
            except Exception as parse_err:
                print(f"修复后解析仍然失败: {parse_err}")

        raise Exception(f"LLM 返回的 JSON 格式无效: {e}\n原始响应长度: {len(response)}")

    except requests.exceptions.Timeout:
        raise Exception("LLM 请求超时（论文文本可能过长，建议使用较短的论文或减少文本量后重试）")
    except requests.exceptions.ConnectionError as e:
        raise Exception(f"LLM 连接失败: {str(e)}")
    except Exception as e:
        raise Exception(f"LLM 调用失败: {str(e)}")


def _fix_truncated_json(text: str, error: json.JSONDecodeError = None) -> str:
    """
    尝试修复截断的 JSON
    使用正则表达式找到所有完整的 term 对象
    """
    if not text.strip().startswith("{"):
        return None

    # 用正则表达式找到所有完整的 term 对象
    # 一个 term 对象以 {" 开始，中间是键值对，以 } 结束
    # 需要正确处理嵌套的 {} 和字符串

    terms = []
    try:
        # 尝试找到 "terms": [...] 部分并提取
        terms_match = re.search(r'"terms"\s*:\s*\[(.*)\]', text, re.DOTALL)
        if terms_match:
            terms_text = terms_match.group(1)
            # 找到所有完整的对象
            terms = _parse_terms_from_text(terms_text)
            if terms:
                return json.dumps({"terms": terms}, ensure_ascii=False)
    except Exception as e:
        print(f"正则匹配失败: {e}")

    # 如果正则方法失败，使用括号计数方法
    return _fix_by_bracket_counting(text)


def _parse_terms_from_text(text: str) -> list:
    """从 terms 数组文本中解析出所有完整的 term 对象"""
    terms = []
    i = 0
    n = len(text)

    while i < n:
        # 跳到下一个 {
        while i < n and text[i] != '{':
            i += 1

        if i >= n:
            break

        # 尝试找到一个完整的 { } 对
        start = i
        brace_count = 0
        in_string = False
        escape_next = False

        j = i
        while j < n:
            c = text[j]

            if escape_next:
                escape_next = False
                j += 1
                continue

            if c == '\\':
                escape_next = True
                j += 1
                continue

            if c == '"':
                in_string = not in_string
                j += 1
                continue

            if not in_string:
                if c == '{':
                    brace_count += 1
                elif c == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        # 找到一个完整的对象
                        obj_text = text[start:j+1]
                        try:
                            obj = json.loads(obj_text)
                            if obj.get("title_en"):
                                terms.append(obj)
                        except:
                            pass
                        i = j + 1
                        break
            j += 1
        else:
            # 没找到完整的对象，退出
            break

        i = j + 1

    return terms


def _fix_by_bracket_counting(text: str) -> str:
    """使用括号计数修复 JSON"""
    # 找到 terms 数组开始
    for pattern in ['"terms": [', '"terms" : [', '"terms":  [']:
        idx = text.find(pattern)
        if idx != -1:
            prefix = text[:idx + len(pattern)]
            array_text = text[idx + len(pattern):]

            # 提取完整的对象
            objects = []
            current = ""
            brace_count = 0
            in_string = False
            escape_next = False

            for c in array_text:
                current += c

                if escape_next:
                    escape_next = False
                    continue

                if c == '\\':
                    escape_next = True
                    continue

                if c == '"':
                    in_string = not in_string
                    continue

                if not in_string:
                    if c == '{':
                        brace_count += 1
                    elif c == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            # 完整的对象
                            objects.append(current.strip().rstrip(','))
                            current = ""

            # 构建结果
            if objects:
                result = prefix + ", ".join(objects) + "]}"
                try:
                    json.loads(result)
                    return result
                except:
                    pass

    return None


def _extract_complete_terms(terms_text: str) -> list:
    """
    从 terms 数组文本中提取所有完整的 term 对象
    """
    terms = []
    current_term = ""
    brace_count = 0
    in_string = False
    escape_next = False

    for i, c in enumerate(terms_text):
        if escape_next:
            current_term += c
            escape_next = False
            continue

        if c == '\\':
            current_term += c
            escape_next = True
            continue

        if c == '"':
            current_term += c
            in_string = not in_string
            continue

        current_term += c

        if not in_string:
            if c == '{':
                brace_count += 1
            elif c == '}':
                brace_count -= 1
                if brace_count == 0:
                    # 完成一个 term 对象
                    term_str = current_term.strip().rstrip(',')
                    if term_str:
                        try:
                            term = json.loads(term_str)
                            if term.get("title_en"):
                                terms.append(term)
                        except:
                            pass
                    current_term = ""

    return terms


def _try_parse_as_is(text: str) -> str:
    """
    尝试直接解析文本，如果失败则尝试修复
    """
    try:
        result = json.loads(text)
        return text
    except json.JSONDecodeError as e:
        pass

    # 尝试添加缺失的闭合括号
    close_count = _count_unclosed_brackets(text)
    if close_count > 0:
        fixed = text + close_count * '}'
        try:
            result = json.loads(fixed)
            return fixed
        except:
            pass

    return None


def _count_unclosed_brackets(text: str) -> int:
    """统计需要添加的闭合括号数量"""
    opens = 0
    in_string = False
    escape_next = False

    for c in text:
        if escape_next:
            escape_next = False
            continue
        if c == '\\':
            escape_next = True
            continue
        if c == '"':
            in_string = not in_string
            continue
        if not in_string:
            if c == '{':
                opens += 1
            elif c == '}':
                opens -= 1

    return max(0, opens)


def get_active_llm_config() -> Optional[dict]:
    """从数据库获取当前激活的 LLM 配置"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))

    from db import query

    configs = query("llm_config", "is_active = ?", [1])
    if configs:
        config = dict(configs[0])
        # 解析 extra_params
        if config.get("extra_params"):
            try:
                config["extra_params"] = json.loads(config["extra_params"])
            except:
                config["extra_params"] = {}
        return config
    return None


if __name__ == "__main__":
    # 测试
    import sys

    if len(sys.argv) > 2:
        provider = sys.argv[1]
        api_key = sys.argv[2]

        config = {
            "provider": provider,
            "api_key": api_key,
            "model": "deepseek-chat"
        }

        client = LLMClient(config)

        messages = [
            {"role": "user", "content": "Hello, please respond with a brief greeting."}
        ]

        response = client.chat(messages)
        print(f"Response: {response}")