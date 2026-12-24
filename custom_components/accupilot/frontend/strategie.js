// Dashboard van Accupilot, te kiezen bij "Dashboard toevoegen".
// De inhoud komt uit dashboard.yaml van de integratie en werkt dus mee bij.
class AccupilotDashboard extends HTMLElement {
  static async generate(config, hass) {
    try {
      return await hass.callWS({ type: "accupilot/dashboard" });
    } catch (fout) {
      return {
        views: [
          {
            title: "Accupilot",
            cards: [
              {
                type: "markdown",
                content: "Het dashboard van Accupilot is niet te laden. Controleer of de integratie is geïnstalleerd en ververs de pagina.",
              },
            ],
          },
        ],
      };
    }
  }
}

if (!customElements.get("ll-strategy-dashboard-accupilot")) {
  customElements.define("ll-strategy-dashboard-accupilot", AccupilotDashboard);
  window.customStrategies = window.customStrategies || [];
  window.customStrategies.push({
    type: "accupilot",
    strategyType: "dashboard",
    name: "Accupilot",
    description: "Bediening, grafieken en instellingen van de batterij. Vraagt echarts-card.",
    documentationURL: "https://github.com/chrisv99/accupilot",
  });
}
