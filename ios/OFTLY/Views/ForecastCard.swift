import SwiftUI

/// "Plan around the forecast": the website's weather and destination planner. Weather is opt-in and only the place name leaves the server (to Open-Meteo).
/// Nothing is guessed: with no forecast the card says why and styling continues without it.
struct ForecastCard: View {
    @ObservedObject var model: LooksModel
    var restyle: () -> Void
    @State private var useWeather: Bool?
    @State private var destination = ""
    @State private var day = 0
    @State private var error: String?

    private func dayLabel(_ d: Int) -> String {
        if d == 0 { return "Today" }; if d == 1 { return "Tomorrow" }
        return (Calendar.current.date(byAdding: .day, value: d, to: Date()) ?? Date()).formatted(.dateTime.weekday(.wide))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionTitle("Plan around the forecast")
            if useWeather == false {
                Text("Turn weather on and OFTLY styles for the temperature, rain, humidity and wind at your destination. Only the place name is sent to Open-Meteo. Nothing is guessed.").font(.footnote).foregroundStyle(Theme.mute)
                Button("Turn weather on") { Task { await enable() } }.buttonStyle(PrimaryButtonStyle())
            } else {
                TextField("Destination, or leave blank for your home city", text: $destination).submitLabel(.go).onSubmit(apply)
                    .padding(.horizontal, 14).frame(minHeight: Theme.minTap)
                    .background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.paper))
                    .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                Picker("Day", selection: $day) { ForEach(0...6, id: \.self) { Text(dayLabel($0)).tag($0) } }.pickerStyle(.menu).tint(Theme.accent)
                Button("Style for this", action: apply).buttonStyle(QuietButtonStyle())
                if let w = model.weather {
                    if w.available { forecast(w) }
                    else { Text((w.reason ?? "No forecast right now.") + " Styling continues without it, and OFTLY won’t guess.").font(.footnote).foregroundStyle(Theme.mute) }
                }
            }
            if let error { Text(error).font(.footnote).foregroundStyle(Theme.danger) }
        }
        .oftlyCard()
        .task {
            guard useWeather == nil else { return }
            let prefs: ProfilePrefs? = try? await APIClient.shared.get("/api/preferences")
            useWeather = prefs?.useWeather ?? false
        }
    }

    private func forecast(_ w: Weather) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text([w.city, w.country].compactMap { $0 }.joined(separator: ", ") + (w.date.map { " · " + $0 } ?? "")).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
            HStack(spacing: 14) {
                if let t = w.tempC { Text("\(Int(t.rounded()))°C").font(.oftlyHeading).foregroundStyle(Theme.accent) }
                VStack(alignment: .leading, spacing: 2) {
                    if let lo = w.tempMin, let hi = w.tempMax { Text("Low \(Int(lo.rounded()))° · High \(Int(hi.rounded()))°") }
                    if let r = w.rainChance { Text("Rain chance \(Int(r.rounded()))%") }
                    if let h = w.humidity, let k = w.windKph { Text("Humidity \(Int(h.rounded()))% · Wind \(Int(k.rounded())) km/h") }
                }.font(.footnote).foregroundStyle(Theme.mute)
            }
            Text("Forecast from \(w.source ?? "Open-Meteo").").font(.caption).foregroundStyle(Theme.mute)
        }.accessibilityElement(children: .combine)
    }

    private func apply() { model.destination = destination.trimmingCharacters(in: .whitespaces); model.day = day; restyle() }
    private func enable() async {
        do { let _: EmptyResponse = try await APIClient.shared.put("/api/preferences", body: WeatherOptIn(useWeather: true)); useWeather = true; error = nil; restyle() }
        catch { self.error = error.localizedDescription }
    }
}
