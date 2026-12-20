use std::collections::HashSet;

use serde::Serialize;
use serde_json::Value;
use sqlx::{PgPool, Row};

const AUTO_MATCH_MIN_SCORE: i32 = 780;

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct CatalogModelCard {
    pub provider_id: String,
    pub provider_name: String,
    pub model_id: String,
    pub name: String,
    pub family: Option<String>,
    pub preset_type: String,
    pub context_window: Option<i32>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Value,
    pub pricing: Value,
    pub metadata: Option<Value>,
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct CatalogMatchCandidate {
    #[serde(flatten)]
    pub card: CatalogModelCard,
    pub match_kind: String,
    pub score: i32,
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct CatalogMatchResult {
    pub auto_match: Option<CatalogMatchCandidate>,
    pub suggestions: Vec<CatalogMatchCandidate>,
}

pub fn infer_preset_type(modalities: &Value) -> String {
    if let Some(outputs) = modalities.get("output").and_then(Value::as_array) {
        let has_image = outputs.iter().any(|value| value.as_str() == Some("image"));
        let has_text = outputs.iter().any(|value| value.as_str() == Some("text"));
        if has_image && !has_text {
            return "image_generation".to_owned();
        }
    }
    "text".to_owned()
}

pub async fn load_available_catalog_cards(
    pool: &PgPool,
) -> Result<Vec<CatalogModelCard>, sqlx::Error> {
    let rows = sqlx::query(
        "SELECT m.provider_id, p.name AS provider_name, m.model_id, m.name, m.family, \
         m.modalities, m.context_window, m.max_output_tokens, m.capabilities, m.pricing, m.metadata \
         FROM model_catalog_models m \
         JOIN model_catalog_providers p ON p.provider_id = m.provider_id \
         WHERE m.available = TRUE AND p.available = TRUE AND m.metadata IS NOT NULL \
         ORDER BY p.name, m.name, m.model_id",
    )
    .fetch_all(pool)
    .await?;

    Ok(rows
        .into_iter()
        .map(|row| {
            let modalities: Value = row.get("modalities");
            CatalogModelCard {
                provider_id: row.get("provider_id"),
                provider_name: row.get("provider_name"),
                model_id: row.get("model_id"),
                name: row.get("name"),
                family: row.get("family"),
                preset_type: infer_preset_type(&modalities),
                context_window: row.get("context_window"),
                max_output_tokens: row.get("max_output_tokens"),
                capabilities: row.get("capabilities"),
                pricing: row.get("pricing"),
                metadata: row.get("metadata"),
            }
        })
        .collect())
}

fn canonical_provider_alias(raw: &str) -> String {
    let lower = raw.trim().to_ascii_lowercase();
    match lower.as_str() {
        "claude" | "anthropic" => "anthropic".to_owned(),
        "gemini" | "google" | "google-ai" | "google_ai" | "google-vertex" => "google".to_owned(),
        "openai" | "openai_responses" | "openai-responses" => "openai".to_owned(),
        "xai" | "x-ai" | "grok" => "xai".to_owned(),
        "qwen" | "dashscope" | "alibaba" => "alibaba".to_owned(),
        "zhipu" | "glm" | "zhipuai" => "zhipuai".to_owned(),
        "moonshot" | "kimi" | "moonshotai" => "moonshotai".to_owned(),
        "deepseek" => "deepseek".to_owned(),
        _ => lower,
    }
}

fn is_ascii_digits(value: &str) -> bool {
    !value.is_empty() && value.bytes().all(|byte| byte.is_ascii_digit())
}

fn strip_version_or_routing_suffix(input: &str) -> String {
    let mut value = input.trim().to_ascii_lowercase();
    for tag in [":free", ":beta", ":online", ":nitro", ":floor", ":exacto"] {
        if let Some(stripped) = value.strip_suffix(tag) {
            value = stripped.to_owned();
        }
    }
    if let Some((head, tail)) = value.rsplit_once('@')
        && tail.len() == 8
        && is_ascii_digits(tail)
    {
        value = head.to_owned();
    }
    if let Some(stripped) = value.strip_suffix("-latest") {
        value = stripped.to_owned();
    }
    // Strip trailing -YYYY-MM-DD
    if value.len() > 11 {
        let split_at = value.len() - 11;
        if value.is_char_boundary(split_at) {
            let suffix = &value[split_at..];
            let bytes = suffix.as_bytes();
            if bytes[0] == b'-'
                && is_ascii_digits(&suffix[1..5])
                && bytes[5] == b'-'
                && is_ascii_digits(&suffix[6..8])
                && bytes[8] == b'-'
                && is_ascii_digits(&suffix[9..11])
            {
                value.truncate(split_at);
            }
        }
    }
    // Strip trailing -YYYYMMDD
    if value.len() > 9 {
        let split_at = value.len() - 9;
        if value.is_char_boundary(split_at) {
            let suffix = &value[split_at..];
            if suffix.starts_with('-') && is_ascii_digits(&suffix[1..]) {
                value.truncate(split_at);
            }
        }
    }
    value
}

fn compact_alnum(input: &str) -> String {
    input
        .chars()
        .filter(char::is_ascii_alphanumeric)
        .map(|ch| ch.to_ascii_lowercase())
        .collect()
}

struct ParsedQuery {
    full_lower: String,
    bare_lower: String,
    bare_stripped: String,
    bare_compact: String,
    bare_stripped_compact: String,
    full_compact: String,
    prefix_providers: HashSet<String>,
    hint_provider: Option<String>,
}

impl ParsedQuery {
    fn parse(query: &str, provider_hint: Option<&str>) -> Option<Self> {
        let trimmed = query.trim();
        if trimmed.is_empty() {
            return None;
        }
        let without_models_prefix = trimmed
            .strip_prefix("models/")
            .or_else(|| trimmed.strip_prefix("MODELS/"))
            .unwrap_or(trimmed)
            .trim();
        if without_models_prefix.is_empty() {
            return None;
        }

        let full_lower = without_models_prefix.to_ascii_lowercase();
        let segments: Vec<&str> = without_models_prefix
            .split('/')
            .map(str::trim)
            .filter(|segment| !segment.is_empty())
            .collect();
        let bare_lower = segments
            .last()
            .copied()
            .unwrap_or(without_models_prefix)
            .to_ascii_lowercase();

        let mut prefix_providers = HashSet::new();
        if segments.len() > 1 {
            for segment in &segments[..segments.len() - 1] {
                prefix_providers.insert(canonical_provider_alias(segment));
            }
        }
        let hint_provider = provider_hint
            .map(str::trim)
            .filter(|hint| !hint.is_empty())
            .map(canonical_provider_alias);

        let bare_stripped = strip_version_or_routing_suffix(&bare_lower);
        let bare_compact = compact_alnum(&bare_lower);
        let bare_stripped_compact = compact_alnum(&bare_stripped);
        let full_compact = compact_alnum(&full_lower);

        Some(Self {
            full_lower,
            bare_lower,
            bare_stripped,
            bare_compact,
            bare_stripped_compact,
            full_compact,
            prefix_providers,
            hint_provider,
        })
    }

    fn provider_bonus(&self, card_provider_id: &str) -> i32 {
        let canonical = canonical_provider_alias(card_provider_id);
        if self.prefix_providers.contains(&canonical) {
            return 30;
        }
        if self.hint_provider.as_deref() == Some(canonical.as_str()) {
            return 20;
        }
        0
    }
}

fn score_card(parsed: &ParsedQuery, card: &CatalogModelCard) -> Option<(i32, &'static str)> {
    let card_model_lower = card.model_id.trim().to_ascii_lowercase();
    let card_name_lower = card.name.trim().to_ascii_lowercase();
    let card_provider_canonical = canonical_provider_alias(&card.provider_id);
    let provider_bonus = parsed.provider_bonus(&card.provider_id);

    // Tier 1: Exact model_id matches (including provider/model_id)
    if parsed.prefix_providers.contains(&card_provider_canonical)
        && card_model_lower == parsed.bare_lower
    {
        return Some((1000, "exact"));
    }
    if card_model_lower == parsed.full_lower {
        return Some((960 + provider_bonus, "exact"));
    }
    if card_model_lower == parsed.bare_lower {
        return Some((930 + provider_bonus, "exact"));
    }

    // Tier 2: Date/tag-stripped or separator-normalized exact matches
    let card_model_stripped = strip_version_or_routing_suffix(&card_model_lower);
    if !parsed.bare_stripped.is_empty() && card_model_stripped == parsed.bare_stripped {
        return Some((860 + provider_bonus, "normalized"));
    }

    let card_model_compact = compact_alnum(&card_model_lower);
    if !parsed.bare_compact.is_empty() && card_model_compact == parsed.bare_compact {
        return Some((840 + provider_bonus, "normalized"));
    }

    let card_model_stripped_compact = compact_alnum(&card_model_stripped);
    if !parsed.bare_stripped_compact.is_empty()
        && card_model_stripped_compact == parsed.bare_stripped_compact
    {
        return Some((820 + provider_bonus, "normalized"));
    }

    // Tier 3: Exact display name match
    let card_name_compact = compact_alnum(&card_name_lower);
    if card_name_lower == parsed.full_lower
        || (!parsed.full_compact.is_empty() && card_name_compact == parsed.full_compact)
    {
        return Some((780 + provider_bonus, "normalized"));
    }

    // Tier 4: Interactive suggestions while typing (never auto-filled automatically)
    let suggestion_bonus = if provider_bonus > 0 { 15 } else { 0 };
    if card_model_lower.starts_with(&parsed.bare_lower)
        || card_name_lower.starts_with(&parsed.full_lower)
    {
        return Some((620 + suggestion_bonus, "suggestion"));
    }
    if parsed.bare_lower.len() >= 2
        && (card_model_lower.contains(&parsed.bare_lower)
            || card_name_lower.contains(&parsed.full_lower))
    {
        return Some((540 + suggestion_bonus, "suggestion"));
    }
    if parsed.bare_compact.len() >= 3
        && (card_model_compact.contains(&parsed.bare_compact)
            || card_name_compact.contains(&parsed.full_compact))
    {
        return Some((500 + suggestion_bonus, "suggestion"));
    }

    None
}

pub fn match_catalog_cards(
    query: &str,
    provider_hint: Option<&str>,
    cards: &[CatalogModelCard],
    limit: usize,
) -> CatalogMatchResult {
    let Some(parsed) = ParsedQuery::parse(query, provider_hint) else {
        return CatalogMatchResult {
            auto_match: None,
            suggestions: Vec::new(),
        };
    };

    let mut ranked: Vec<CatalogMatchCandidate> = cards
        .iter()
        .filter_map(|card| {
            let (score, match_kind) = score_card(&parsed, card)?;
            Some(CatalogMatchCandidate {
                card: card.clone(),
                match_kind: match_kind.to_owned(),
                score,
            })
        })
        .collect();

    ranked.sort_by(|left, right| {
        right
            .score
            .cmp(&left.score)
            .then_with(|| left.card.model_id.len().cmp(&right.card.model_id.len()))
            .then_with(|| left.card.provider_id.cmp(&right.card.provider_id))
            .then_with(|| left.card.model_id.cmp(&right.card.model_id))
    });

    let auto_match = ranked
        .first()
        .filter(|candidate| candidate.score >= AUTO_MATCH_MIN_SCORE)
        .cloned();
    ranked.truncate(limit);

    CatalogMatchResult {
        auto_match,
        suggestions: ranked,
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{CatalogModelCard, infer_preset_type, match_catalog_cards};

    fn card(
        provider_id: &str,
        provider_name: &str,
        model_id: &str,
        name: &str,
    ) -> CatalogModelCard {
        CatalogModelCard {
            provider_id: provider_id.to_owned(),
            provider_name: provider_name.to_owned(),
            model_id: model_id.to_owned(),
            name: name.to_owned(),
            family: None,
            preset_type: "text".to_owned(),
            context_window: Some(128_000),
            max_output_tokens: Some(16_384),
            capabilities: json!({"temperature": true, "reasoning": false}),
            pricing: json!({"input": 2.5, "output": 10.0}),
            metadata: Some(json!({"schema_version": "blackbox.model-catalog.v1"})),
        }
    }

    fn sample_cards() -> Vec<CatalogModelCard> {
        vec![
            card("openai", "OpenAI", "gpt-4o", "GPT-4o"),
            card("openai", "OpenAI", "gpt-4o-mini", "GPT-4o mini"),
            card(
                "anthropic",
                "Anthropic",
                "claude-sonnet-4-5",
                "Claude Sonnet 4.5",
            ),
            card(
                "anthropic",
                "Anthropic",
                "claude-3-5-sonnet",
                "Claude 3.5 Sonnet",
            ),
            card("google", "Google", "gemini-2.5-pro", "Gemini 2.5 Pro"),
            card("google", "Google", "gemini-2.5-flash", "Gemini 2.5 Flash"),
            card("deepseek", "DeepSeek", "deepseek-chat", "DeepSeek Chat"),
            card(
                "deepseek",
                "DeepSeek",
                "deepseek-reasoner",
                "DeepSeek Reasoner",
            ),
        ]
    }

    #[test]
    fn matches_exact_prefixed_dated_and_separator_variants() {
        let cards = sample_cards();

        let exact = match_catalog_cards("openai/gpt-4o", None, &cards, 5);
        assert_eq!(
            exact.auto_match.as_ref().map(|m| m.card.model_id.as_str()),
            Some("gpt-4o")
        );
        assert_eq!(
            exact.auto_match.as_ref().map(|m| m.match_kind.as_str()),
            Some("exact")
        );

        let dated = match_catalog_cards("claude-sonnet-4-5-20250929", Some("claude"), &cards, 5);
        assert_eq!(
            dated.auto_match.as_ref().map(|m| m.card.model_id.as_str()),
            Some("claude-sonnet-4-5")
        );
        assert_eq!(
            dated.auto_match.as_ref().map(|m| m.match_kind.as_str()),
            Some("normalized")
        );

        let dot_variant = match_catalog_cards("anthropic/claude-3.5-sonnet:free", None, &cards, 5);
        assert_eq!(
            dot_variant
                .auto_match
                .as_ref()
                .map(|m| m.card.model_id.as_str()),
            Some("claude-3-5-sonnet")
        );

        let gemini_models_prefix =
            match_catalog_cards("models/gemini-2.5-pro", Some("gemini"), &cards, 5);
        assert_eq!(
            gemini_models_prefix
                .auto_match
                .as_ref()
                .map(|m| m.card.model_id.as_str()),
            Some("gemini-2.5-pro")
        );

        let by_display_name = match_catalog_cards("Gemini 2.5 Pro", None, &cards, 5);
        assert_eq!(
            by_display_name
                .auto_match
                .as_ref()
                .map(|m| m.card.model_id.as_str()),
            Some("gemini-2.5-pro")
        );
    }

    #[test]
    fn avoids_false_auto_match_for_unknown_or_ambiguous_queries_while_keeping_suggestions() {
        let cards = sample_cards();

        // Unknown gateway alias must NOT auto-match an unrelated model
        let unknown = match_catalog_cards("deepseek-flash", Some("axonhub"), &cards, 5);
        assert!(unknown.auto_match.is_none());

        // Partial prefix returns suggestions for interactive picker, but does NOT auto-fill
        let partial = match_catalog_cards("gemini-2.5", Some("gemini"), &cards, 5);
        assert!(partial.auto_match.is_none());
        assert_eq!(partial.suggestions.len(), 2);
        assert_eq!(partial.suggestions[0].match_kind, "suggestion");
    }

    #[test]
    fn infers_image_generation_preset_type_only_for_image_only_outputs() {
        assert_eq!(
            infer_preset_type(&json!({"input": ["text"], "output": ["image"]})),
            "image_generation"
        );
        assert_eq!(
            infer_preset_type(&json!({"input": ["text", "image"], "output": ["text", "image"]})),
            "text"
        );
        assert_eq!(infer_preset_type(&json!({})), "text");
    }
}
