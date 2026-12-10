import { getCountryName, initLocaleControls, initResponsiveNavbar } from "./i18n.js?v=3";
import { trackEvent } from "./analytics.js?v=4";

export function initSecondaryPage() {
  initResponsiveNavbar();
  const locState = initLocaleControls((next) => {
    const hiddenLang = document.getElementById("support-lang");
    const hiddenCountry = document.getElementById("support-country");
    if (hiddenLang) hiddenLang.value = next.lang;
    if (hiddenCountry) hiddenCountry.value = getCountryName(next.country, next.lang);
  });

  const hiddenLang = document.getElementById("support-lang");
  const hiddenCountry = document.getElementById("support-country");
  if (hiddenLang) hiddenLang.value = locState.lang;
  if (hiddenCountry) hiddenCountry.value = getCountryName(locState.country, locState.lang);

  const supportForm = document.getElementById("support-form");
  if (supportForm) {
    supportForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const fd = new FormData(supportForm);
      const subject = `[Man Of Tech Support] ${fd.get("topic")} — ${fd.get("product")}`;
      const body = [
        `Customer Name: ${fd.get("name")}`,
        `Customer Email: ${fd.get("email")}`,
        `Country: ${fd.get("country")}`,
        `Language: ${fd.get("language")}`,
        `Product / Service: ${fd.get("product")}`,
        `Topic: ${fd.get("topic")}`,
        `Order / Receipt Reference: ${fd.get("order_id") || "N/A"}`,
        "",
        "Message:",
        String(fd.get("message") || ""),
      ].join("\n");
      trackEvent("generate_lead", {
        form_id: "support-form",
        product_name: String(fd.get("product") || ""),
        support_topic: String(fd.get("topic") || ""),
      });
      window.location.href = `mailto:laynefaler@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    });
  }
}
