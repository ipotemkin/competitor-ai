"""
Сервис для работы с ProxyAPI (OpenAI-совместимый API)
https://proxyapi.ru/docs/openai-text-generation
"""
import base64
import json
import re
import time
import logging
from typing import List, Optional

from openai import OpenAI

from backend.config import settings
from backend.models.schemas import CompetitorAnalysis, ImageAnalysis

# Логгер для сервиса
logger = logging.getLogger("competitor_monitor.openai")


def _clamp_score_0_10(raw) -> Optional[int]:
    if raw is None:
        return None
    try:
        value = int(round(float(raw)))
    except (TypeError, ValueError):
        return None
    return max(0, min(10, value))


def _norm_string_list(raw) -> List[str]:
    if not isinstance(raw, list):
        return []
    out: List[str] = []
    for item in raw:
        if item is None:
            continue
        text = str(item).strip()
        if text:
            out.append(text)
    return out


def _competitor_from_dict(
    data: dict,
    *,
    include_site_metrics: bool = True,
) -> CompetitorAnalysis:
    kw = dict(
        strengths=_norm_string_list(data.get("strengths")),
        weaknesses=_norm_string_list(data.get("weaknesses")),
        unique_offers=_norm_string_list(data.get("unique_offers")),
        recommendations=_norm_string_list(data.get("recommendations")),
        summary=str(data.get("summary") or ""),
    )
    if include_site_metrics:
        kw["design_score"] = _clamp_score_0_10(data.get("design_score"))
        kw["animation_potential"] = _clamp_score_0_10(
            data.get("animation_potential")
        )
        kw["publicity_abundance"] = _clamp_score_0_10(
            data.get("publicity_abundance")
        )
        kw["content_types"] = _norm_string_list(
            data.get("content_types")
        )
    return CompetitorAnalysis(**kw)


def _image_analysis_from_dict(data: dict) -> ImageAnalysis:
    design = _clamp_score_0_10(data.get("design_score"))
    vs = _clamp_score_0_10(data.get("visual_style_score"))
    if vs is None:
        vs = design
    if vs is None:
        vs = 5
    return ImageAnalysis(
        description=str(data.get("description") or ""),
        marketing_insights=_norm_string_list(
            data.get("marketing_insights")
        ),
        visual_style_score=vs,
        visual_style_analysis=str(
            data.get("visual_style_analysis") or ""
        ),
        design_score=design,
        animation_potential=_clamp_score_0_10(
            data.get("animation_potential")
        ),
        publicity_abundance=_clamp_score_0_10(
            data.get("publicity_abundance")
        ),
        content_types=_norm_string_list(data.get("content_types")),
        recommendations=_norm_string_list(data.get("recommendations")),
    )


class OpenAIService:
    """Сервис для анализа через ProxyAPI"""
    
    def __init__(self):
        logger.info("=" * 50)
        logger.info("Инициализация OpenAI сервиса")
        logger.info(f"  Base URL: {settings.proxy_api_base_url}")
        logger.info(f"  Модель текста: {settings.openai_model}")
        logger.info(f"  Модель vision: {settings.openai_vision_model}")
        logger.info(f"  API ключ: {'*' * 10}...{settings.proxy_api_key[-4:] if settings.proxy_api_key else 'НЕ ЗАДАН'}")
        
        # ProxyAPI - OpenAI-совместимый API для России
        self.client = OpenAI(
            api_key=settings.proxy_api_key,
            base_url=settings.proxy_api_base_url
        )
        self.model = settings.openai_model
        self.vision_model = settings.openai_vision_model
        
        logger.info("OpenAI сервис инициализирован успешно ✓")
        logger.info("=" * 50)
    
    def _parse_json_response(self, content: str) -> dict:
        """Извлечь JSON из ответа модели"""
        logger.debug(f"Парсинг JSON ответа, длина: {len(content)} символов")
        
        # Пробуем найти JSON в markdown блоке
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', content)
        if json_match:
            content = json_match.group(1)
            logger.debug("JSON найден в markdown блоке")
        
        # Пробуем найти JSON объект
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            content = json_match.group(0)
            logger.debug("JSON объект извлечён")
        
        try:
            result = json.loads(content)
            logger.debug(f"JSON успешно распарсен, ключей: {len(result)}")
            return result
        except json.JSONDecodeError as e:
            logger.warning(f"Ошибка парсинга JSON: {e}")
            logger.debug(f"Проблемный контент: {content[:200]}...")
            return {}
    
    async def analyze_text(
        self,
        text: str,
        *,
        include_site_metrics: bool = False,
    ) -> CompetitorAnalysis:
        """Анализ текста конкурента.

        include_site_metrics: оценки дизайна/анимации/рекламы и типы
        контента — только для контекста сайта (парсинг без скриншота).
        Обычный анализ текста их не запрашивает.
        """
        logger.info("=" * 50)
        logger.info("📝 АНАЛИЗ ТЕКСТА КОНКУРЕНТА")
        logger.info(f"  Длина текста: {len(text)} символов")
        logger.info(f"  Превью: {text[:100]}...")
        logger.info(f"  Модель: {self.model}")
        logger.info(f"  Метрики сайта: {'да' if include_site_metrics else 'нет'}")

        if include_site_metrics:
            system_prompt = (
                "Ты — эксперт по конкурентному анализу. По фрагментам "
                "страницы сайта (title, H1, абзац) оцени конкурента и "
                "верни структурированный JSON-ответ.\n\n"
                "Формат ответа (строго JSON):\n"
                "{\n"
                '    "strengths": ["сильная сторона 1", ...],\n'
                '    "weaknesses": ["слабая сторона 1", ...],\n'
                '    "unique_offers": ["уникальное предложение 1", ...],\n'
                '    "design_score": 7,\n'
                '    "animation_potential": 7,\n'
                '    "publicity_abundance": 7,\n'
                '    "content_types": ["тип 1", ...],\n'
                '    "recommendations": ["рекомендация 1", ...],\n'
                '    "summary": "Краткое резюме"\n'
                "}\n\n"
                "Важно:\n"
                "- strengths, weaknesses, unique_offers, recommendations: "
                "по 3–5 пунктов; content_types: 3–8 меток.\n"
                "- design_score, animation_potential, publicity_abundance: "
                "целые 0–10 (оценка по косвенным признакам в тексте).\n"
                "- Пиши на русском; рекомендации конкретные.\n"
            )
        else:
            system_prompt = (
                "Ты — эксперт по конкурентному анализу. Проанализируй "
                "предоставленный текст конкурента и верни структурированный "
                "JSON-ответ.\n\n"
                "Формат ответа (строго JSON):\n"
                "{\n"
                '    "strengths": ["сильная сторона 1", ...],\n'
                '    "weaknesses": ["слабая сторона 1", ...],\n'
                '    "unique_offers": ["уникальное предложение 1", ...],\n'
                '    "recommendations": ["рекомендация 1", ...],\n'
                '    "summary": "Краткое резюме анализа"\n'
                "}\n\n"
                "Важно:\n"
                "- Каждый массив: 3–5 пунктов.\n"
                "- Пиши на русском языке; рекомендации конкретные.\n"
            )

        start_time = time.time()
        logger.info("  Отправка запроса к API...")
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Проанализируй текст конкурента:\n\n{text}"}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            elapsed = time.time() - start_time
            logger.info(f"  ✓ Ответ получен за {elapsed:.2f} сек")
            
            content = response.choices[0].message.content
            logger.info(f"  Длина ответа: {len(content)} символов")
            logger.debug(f"  Использовано токенов: {response.usage.total_tokens if response.usage else 'N/A'}")
            
            data = self._parse_json_response(content)
            
            result = _competitor_from_dict(
                data,
                include_site_metrics=include_site_metrics,
            )
            
            logger.info(
                f"  Результат: {len(result.strengths)} сильных, "
                f"{len(result.weaknesses)} слабых сторон"
            )
            if include_site_metrics:
                logger.info(
                    f"  Оценки: дизайн={result.design_score}, "
                    f"анимация={result.animation_potential}, "
                    f"реклама={result.publicity_abundance}, "
                    f"типов контента={len(result.content_types)}"
                )
            logger.info("=" * 50)
            
            return result
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"  ✗ Ошибка API за {elapsed:.2f} сек: {e}")
            logger.error("=" * 50)
            raise
    
    async def analyze_image(self, image_base64: str, mime_type: str = "image/jpeg") -> ImageAnalysis:
        """Анализ изображения (баннер, сайт, упаковка)"""
        logger.info("=" * 50)
        logger.info("🖼️ АНАЛИЗ ИЗОБРАЖЕНИЯ")
        logger.info(f"  Размер base64: {len(image_base64)} символов")
        logger.info(f"  MIME тип: {mime_type}")
        logger.info(f"  Модель: {self.vision_model}")
        
        system_prompt = (
            "Ты — эксперт по визуальному маркетингу и дизайну. "
            "Проанализируй изображение конкурента (баннер, скриншот "
            "сайта, упаковка и т.д.) и верни структурированный "
            "JSON-ответ.\n\n"
            "Формат ответа (строго JSON):\n"
            "{\n"
            '    "description": "Что изображено",\n'
            '    "marketing_insights": ["инсайт 1", ...],\n'
            '    "visual_style_score": 7,\n'
            '    "visual_style_analysis": "Палитра, шрифты, композиция",\n'
            '    "design_score": 7,\n'
            '    "animation_potential": 7,\n'
            '    "publicity_abundance": 7,\n'
            '    "content_types": ["тип 1", ...],\n'
            '    "recommendations": ["рекомендация 1", ...]\n'
            "}\n\n"
            "Важно:\n"
            "- visual_style_score и design_score: целые 0–10. "
            "visual_style — палитра, типографика, композиция; "
            "design_score — дизайн и UX/UI в целом (та же шкала, что "
            "в текстовом анализе конкурента).\n"
            "- animation_potential 0–10: анимация и интерактив, если "
            "видно на изображении.\n"
            "- publicity_abundance 0–10: насыщенность рекламой на кадре.\n"
            "- content_types: 3–8 коротких меток (video, баннер, статья, "
            "форма, CTA и т.д.).\n"
            "- marketing_insights и recommendations: по 3–5 пунктов.\n"
            "- Пиши на русском языке.\n"
        )

        start_time = time.time()
        logger.info("  Отправка запроса к Vision API...")
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Проанализируй это изображение конкурента с точки зрения маркетинга и дизайна:"
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            elapsed = time.time() - start_time
            logger.info(f"  ✓ Ответ получен за {elapsed:.2f} сек")
            
            content = response.choices[0].message.content
            logger.info(f"  Длина ответа: {len(content)} символов")
            
            data = self._parse_json_response(content)
            
            result = _image_analysis_from_dict(data)
            
            logger.info(
                f"  Результат: стиль {result.visual_style_score}/10, "
                f"дизайн {result.design_score}"
            )
            logger.info(
                f"  Инсайтов: {len(result.marketing_insights)}, "
                f"рекомендаций: {len(result.recommendations)}, "
                f"типов контента: {len(result.content_types)}"
            )
            logger.info("=" * 50)
            
            return result
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"  ✗ Ошибка Vision API за {elapsed:.2f} сек: {e}")
            logger.error("=" * 50)
            raise
    
    async def analyze_parsed_content(
        self, 
        title: Optional[str], 
        h1: Optional[str], 
        paragraph: Optional[str]
    ) -> CompetitorAnalysis:
        """Анализ распарсенного контента сайта"""
        logger.info("📄 Анализ распарсенного контента")
        logger.info(f"  Title: {title[:50] if title else 'N/A'}...")
        logger.info(f"  H1: {h1[:50] if h1 else 'N/A'}...")
        logger.info(f"  Абзац: {paragraph[:50] if paragraph else 'N/A'}...")
        
        content_parts = []
        if title:
            content_parts.append(f"Заголовок страницы (title): {title}")
        if h1:
            content_parts.append(f"Главный заголовок (H1): {h1}")
        if paragraph:
            content_parts.append(f"Первый абзац: {paragraph}")
        
        combined_text = "\n\n".join(content_parts)
        
        if not combined_text.strip():
            logger.warning("  ⚠ Контент пустой, возвращаем пустой анализ")
            return CompetitorAnalysis(
                summary="Не удалось извлечь контент для анализа"
            )
        
        return await self.analyze_text(
            combined_text,
            include_site_metrics=True,
        )
    
    async def analyze_website_screenshot(
        self,
        screenshot_base64: str,
        url: str,
        title: Optional[str] = None,
        h1: Optional[str] = None,
        first_paragraph: Optional[str] = None
    ) -> CompetitorAnalysis:
        """Комплексный анализ сайта конкурента по скриншоту"""
        logger.info("=" * 50)
        logger.info("🌐 КОМПЛЕКСНЫЙ АНАЛИЗ САЙТА")
        logger.info(f"  URL: {url}")
        logger.info(f"  Title: {title[:50] if title else 'N/A'}...")
        logger.info(f"  H1: {h1[:50] if h1 else 'N/A'}...")
        logger.info(f"  Размер скриншота: {len(screenshot_base64)} символов base64")
        logger.info(f"  Модель: {self.vision_model}")
        
        # Формируем контекст из извлечённых данных
        context_parts = [f"URL сайта: {url}"]
        if title:
            context_parts.append(f"Title страницы: {title}")
        if h1:
            context_parts.append(f"Главный заголовок (H1): {h1}")
        if first_paragraph:
            context_parts.append(f"Текст на странице: {first_paragraph[:300]}")
        
        context = "\n".join(context_parts)
        logger.debug(f"  Контекст:\n{context}")
        
        system_prompt = (
            "Ты — эксперт по конкурентному анализу и UX/UI. "
            "Проанализируй скриншот сайта конкурента и верни "
            "структурированный JSON-ответ.\n\n"
            "Формат ответа (строго JSON):\n"
            "{\n"
            '    "strengths": ["сильная сторона 1", ...],\n'
            '    "weaknesses": ["слабая сторона 1", ...],\n'
            '    "unique_offers": ["УТП/фича 1", ...],\n'
            '    "design_score": 7,\n'
            '    "animation_potential": 7,\n'
            '    "publicity_abundance": 7,\n'
            '    "content_types": ["тип 1", "тип 2", ...],\n'
            '    "recommendations": ["рекомендация 1", ...],\n'
            '    "summary": "Комплексное резюме"\n'
            "}\n\n"
            "Оцени по скриншоту: дизайн, анимацию/интерактив (если "
            "заметно), рекламные блоки, типы контента.\n\n"
            "Важно:\n"
            "- strengths, weaknesses, unique_offers, recommendations: "
            "4–6 пунктов; content_types: 3–8 меток.\n"
            "- design_score, animation_potential, publicity_abundance: "
            "целые 0–10.\n"
            "- Пиши на русском; рекомендации конкретные.\n"
        )

        start_time = time.time()
        logger.info("  Отправка скриншота в Vision API...")
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"Проведи комплексный конкурентный анализ этого сайта:\n\n{context}"
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{screenshot_base64}"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.7,
                max_tokens=3000
            )
            
            elapsed = time.time() - start_time
            logger.info(f"  ✓ Ответ получен за {elapsed:.2f} сек")
            
            content = response.choices[0].message.content
            logger.info(f"  Длина ответа: {len(content)} символов")
            
            data = self._parse_json_response(content)
            
            result = _competitor_from_dict(data)
            
            logger.info(f"  Результат:")
            logger.info(f"    - Сильных сторон: {len(result.strengths)}")
            logger.info(f"    - Слабых сторон: {len(result.weaknesses)}")
            logger.info(f"    - УТП: {len(result.unique_offers)}")
            logger.info(f"    - Рекомендаций: {len(result.recommendations)}")
            logger.info(
                f"    - Оценки: дизайн={result.design_score}, "
                f"анимация={result.animation_potential}, "
                f"реклама={result.publicity_abundance}"
            )
            logger.info(
                f"    - Типов контента: {len(result.content_types)}"
            )
            logger.info(f"  Резюме: {result.summary[:100]}...")
            logger.info("=" * 50)
            
            return result
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"  ✗ Ошибка Vision API за {elapsed:.2f} сек: {e}")
            logger.error("=" * 50)
            raise


# Глобальный экземпляр
logger.info("Создание глобального экземпляра OpenAI сервиса...")
openai_service = OpenAIService()
