import Foundation

extension Components.Schemas.CharacterAutomationRequest {
    // The generated synthesized encoder omits nil, but PUT requires all bindings,
    // including explicit null values when returning to the default template.
    public func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(diaryAutoRule, forKey: .diaryAutoRule)
        try container.encode(diaryEnabled, forKey: .diaryEnabled)
        try container.encode(diarySchemeId, forKey: .diarySchemeId)
        try container.encode(diaryTemplateId, forKey: .diaryTemplateId)
        try container.encode(momentAutoRule, forKey: .momentAutoRule)
        try container.encode(momentEnabled, forKey: .momentEnabled)
        try container.encode(momentSchemeId, forKey: .momentSchemeId)
        try container.encode(momentTemplateId, forKey: .momentTemplateId)
    }
}
