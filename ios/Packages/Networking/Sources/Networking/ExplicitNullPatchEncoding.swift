import Foundation

/// Carries the exact JSON keys that a PATCH request wants to serialize as explicit `null`
/// (instead of omitting them as Swift's synthesized `encodeIfPresent` does for `nil`).
enum ExplicitNullPatchContext {
    @TaskLocal static var nullKeys: Set<String> = []

    static func encode<K: CodingKey, V: Encodable>(
        _ value: V?,
        forKey key: K,
        into container: inout KeyedEncodingContainer<K>
    ) throws {
        if let value {
            try container.encode(value, forKey: key)
        } else if nullKeys.contains(key.stringValue) {
            try container.encodeNil(forKey: key)
        }
    }
}

extension Components.Schemas.AnniversaryUpdate {
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try ExplicitNullPatchContext.encode(date, forKey: .date, into: &container)
        try ExplicitNullPatchContext.encode(note, forKey: .note, into: &container)
        try ExplicitNullPatchContext.encode(title, forKey: .title, into: &container)
    }
}

extension Components.Schemas.CharacterUpdateRequest {
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try ExplicitNullPatchContext.encode(avatarUrl, forKey: .avatarUrl, into: &container)
        try ExplicitNullPatchContext.encode(chatSchemeId, forKey: .chatSchemeId, into: &container)
        try ExplicitNullPatchContext.encode(diaryAutoRule, forKey: .diaryAutoRule, into: &container)
        try ExplicitNullPatchContext.encode(diaryEnabled, forKey: .diaryEnabled, into: &container)
        try ExplicitNullPatchContext.encode(diarySchemeId, forKey: .diarySchemeId, into: &container)
        try ExplicitNullPatchContext.encode(diaryTemplateId, forKey: .diaryTemplateId, into: &container)
        try ExplicitNullPatchContext.encode(festivalsEnabled, forKey: .festivalsEnabled, into: &container)
        try ExplicitNullPatchContext.encode(memoryEnabled, forKey: .memoryEnabled, into: &container)
        try ExplicitNullPatchContext.encode(momentAutoRule, forKey: .momentAutoRule, into: &container)
        try ExplicitNullPatchContext.encode(momentEnabled, forKey: .momentEnabled, into: &container)
        try ExplicitNullPatchContext.encode(momentSchemeId, forKey: .momentSchemeId, into: &container)
        try ExplicitNullPatchContext.encode(momentTemplateId, forKey: .momentTemplateId, into: &container)
        try ExplicitNullPatchContext.encode(name, forKey: .name, into: &container)
        try ExplicitNullPatchContext.encode(promptTemplateId, forKey: .promptTemplateId, into: &container)
    }
}

extension Components.Schemas.UserProfileUpdate {
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try ExplicitNullPatchContext.encode(avatarUrl, forKey: .avatarUrl, into: &container)
        try ExplicitNullPatchContext.encode(birthday, forKey: .birthday, into: &container)
        try ExplicitNullPatchContext.encode(persona, forKey: .persona, into: &container)
        try ExplicitNullPatchContext.encode(signature, forKey: .signature, into: &container)
        try ExplicitNullPatchContext.encode(username, forKey: .username, into: &container)
    }
}

extension Components.Schemas.ConversationUpdateRequest {
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try ExplicitNullPatchContext.encode(generationConfig, forKey: .generationConfig, into: &container)
        try ExplicitNullPatchContext.encode(modelPresetId, forKey: .modelPresetId, into: &container)
        try ExplicitNullPatchContext.encode(status, forKey: .status, into: &container)
        try ExplicitNullPatchContext.encode(title, forKey: .title, into: &container)
        try ExplicitNullPatchContext.encode(userProfileId, forKey: .userProfileId, into: &container)
    }
}

extension Components.Schemas.UserUpdate {
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try ExplicitNullPatchContext.encode(barkEnabled, forKey: .barkEnabled, into: &container)
        try ExplicitNullPatchContext.encode(barkNotifyChat, forKey: .barkNotifyChat, into: &container)
        try ExplicitNullPatchContext.encode(barkUrl, forKey: .barkUrl, into: &container)
        try ExplicitNullPatchContext.encode(displaySettings, forKey: .displaySettings, into: &container)
        try ExplicitNullPatchContext.encode(timezone, forKey: .timezone, into: &container)
        try ExplicitNullPatchContext.encode(username, forKey: .username, into: &container)
    }
}
