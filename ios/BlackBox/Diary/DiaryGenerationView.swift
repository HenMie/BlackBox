import SwiftUI
import DesignSystem

struct DiaryGenerationView: View {
    let character: CharacterSummary
    @Environment(AppState.self) private var appState
    @State private var detailTarget: DiaryEntrySummary?

    var body: some View {
        ScrollView {
            SocialGenerationView(
                characterId: character.id,
                kind: .diary,
                onOpenDiary: { detailTarget = $0 }
            )
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .bbCardSurface(cornerRadius: 16)
            .padding(16)
            .bbReadableWidth(760)
        }
        .bbPaperBackdrop()
        .navigationTitle("让\(character.name)写日记")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .navigationDestination(item: $detailTarget) { entry in
            DiaryDetailView(
                entry: entry,
                characterId: character.id,
                characterName: character.name,
                memoryEnabled: character.memoryEnabled,
                client: appState.client,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
    }
}
