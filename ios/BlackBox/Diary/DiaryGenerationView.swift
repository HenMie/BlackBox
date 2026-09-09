import SwiftUI
import DesignSystem

struct DiaryGenerationView: View {
    let character: CharacterSummary
    @Environment(AppState.self) private var appState
    @State private var detailTarget: DiaryEntrySummary?

    var body: some View {
        ScrollView {
            SocialGenerationView(characterId: character.id, kind: .diary,
                                 onOpenDiary: { detailTarget = $0 })
                .padding(20)
                .frame(maxWidth: 760).frame(maxWidth: .infinity)
        }
        .bbPaperBackdrop()
        .navigationTitle("写这一天")
        .navigationBarTitleDisplayMode(.inline)
        .navigationDestination(item: $detailTarget) { entry in
            DiaryDetailView(entry: entry, characterId: character.id, characterName: character.name,
                            memoryEnabled: character.memoryEnabled, client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() })
        }
    }
}
