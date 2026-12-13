// Acme Notes Sender for macOS: signs in to a running Acme Notes server and sends a note into one of your notebooks.
// A deliberately small desktop client, so a test can go from a native app to the website (check the note arrived).
// Build: ./build.sh  (Swift from Xcode or the Command Line Tools; no Xcode project needed)
import SwiftUI

struct Notebook: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
}

private struct NotebookList: Decodable { let notebooks: [Notebook] }
private struct ApiError: Decodable { let error: String }

@MainActor
final class Sender: ObservableObject {
    @Published var server = "http://127.0.0.1:8765"
    @Published var email = ""
    @Published var password = ""
    @Published var notebooks: [Notebook] = []
    @Published var notebookId: Int?
    @Published var title = ""
    @Published var text = ""
    @Published var status = "Not signed in"
    @Published var signedIn = false

    private let session: URLSession = {
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = HTTPCookieStorage()  // our own: the server's sid cookie lives here only
        config.httpCookieAcceptPolicy = .always
        return URLSession(configuration: config)
    }()

    private func request(_ method: String, _ path: String, _ body: [String: String]? = nil) async throws -> Data {
        guard let url = URL(string: server.trimmingCharacters(in: .whitespaces) + path) else {
            throw NSError(domain: "Acme", code: 0, userInfo: [NSLocalizedDescriptionKey: "That is not a server address"])
        }
        var req = URLRequest(url: url)
        req.httpMethod = method
        if let body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, response) = try await session.data(for: req)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        if !(200..<300).contains(code) {
            let message = (try? JSONDecoder().decode(ApiError.self, from: data))?.error ?? "HTTP \(code)"
            throw NSError(domain: "Acme", code: code, userInfo: [NSLocalizedDescriptionKey: message])
        }
        return data
    }

    func signIn() async {
        status = "Signing in…"
        do {
            _ = try await request("POST", "/api/login", ["email": email, "password": password])
            let list = try JSONDecoder().decode(NotebookList.self, from: try await request("GET", "/api/notebooks"))
            notebooks = list.notebooks
            notebookId = notebooks.first?.id
            signedIn = true
            status = "Signed in as \(email)"
        } catch {
            signedIn = false
            status = "Sign-in failed: \(error.localizedDescription)"
        }
    }

    func send() async {
        guard let id = notebookId else { status = "Choose a notebook"; return }
        status = "Sending…"
        do {
            _ = try await request("POST", "/api/notebooks/\(id)/notes", ["title": title, "text": text])
            let name = notebooks.first { $0.id == id }?.name ?? "the notebook"
            status = "Sent \"\(title)\" to \(name)"
            title = ""
            text = ""
        } catch {
            status = "Not sent: \(error.localizedDescription)"
        }
    }
}

struct ContentView: View {
    @StateObject private var sender = Sender()

    var body: some View {
        Form {
            Section("Account") {
                TextField("Server", text: $sender.server).accessibilityLabel("Server")
                TextField("Email", text: $sender.email).accessibilityLabel("Email")
                SecureField("Password", text: $sender.password).accessibilityLabel("Password")
                Button("Sign in") { Task { await sender.signIn() } }
                    .keyboardShortcut(.defaultAction)
                    .disabled(sender.email.isEmpty || sender.password.isEmpty)
            }
            Section("Note") {
                Picker("Notebook", selection: $sender.notebookId) {
                    ForEach(sender.notebooks) { Text($0.name).tag(Optional($0.id)) }
                }
                .accessibilityLabel("Notebook")
                TextField("Title", text: $sender.title).accessibilityLabel("Title")
                TextField("Text", text: $sender.text, axis: .vertical).lineLimit(3...6).accessibilityLabel("Text")
                Button("Send note") { Task { await sender.send() } }
                    .disabled(!sender.signedIn || sender.title.isEmpty)
            }
            Text(sender.status).accessibilityLabel("Status").accessibilityValue(sender.status).foregroundStyle(.secondary)
        }
        .formStyle(.grouped)
        .frame(minWidth: 420, minHeight: 440)
    }
}

@main
struct AcmeNotesSenderApp: App {
    var body: some Scene {
        WindowGroup("Acme Notes Sender") { ContentView() }
    }
}
