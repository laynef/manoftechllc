/**
 * Global language, country, currency, and storefront routing module for Man Of Tech LLC.
 * 100% client-side, zero tracking cookies, zero external network dependencies.
 */

export const LANGUAGES = [
  { code: "en", name: "English", rtl: false },
  { code: "es", name: "Español", rtl: false },
  { code: "es-419", name: "Español (Latinoamérica)", rtl: false },
  { code: "fr", name: "Français", rtl: false },
  { code: "de", name: "Deutsch", rtl: false },
  { code: "pt-BR", name: "Português (Brasil)", rtl: false },
  { code: "pt", name: "Português", rtl: false },
  { code: "it", name: "Italiano", rtl: false },
  { code: "ja", name: "日本語", rtl: false },
  { code: "ko", name: "한국어", rtl: false },
  { code: "zh-Hans", name: "简体中文", rtl: false },
  { code: "zh-Hant", name: "繁體中文", rtl: false },
  { code: "ar", name: "العربية", rtl: true },
  { code: "hi", name: "हिन्दी", rtl: false },
  { code: "ru", name: "Русский", rtl: false },
  { code: "uk", name: "Українська", rtl: false },
  { code: "nl", name: "Nederlands", rtl: false },
  { code: "tr", name: "Türkçe", rtl: false },
  { code: "pl", name: "Polski", rtl: false },
  { code: "vi", name: "Tiếng Việt", rtl: false },
  { code: "th", name: "ไทย", rtl: false },
  { code: "id", name: "Bahasa Indonesia", rtl: false },
  { code: "ms", name: "Bahasa Melayu", rtl: false },
  { code: "sv", name: "Svenska", rtl: false },
  { code: "da", name: "Dansk", rtl: false },
  { code: "fi", name: "Suomi", rtl: false },
  { code: "no", name: "Norsk", rtl: false },
  { code: "cs", name: "Čeština", rtl: false },
  { code: "ro", name: "Română", rtl: false },
  { code: "el", name: "Ελληνικά", rtl: false },
  { code: "hu", name: "Magyar", rtl: false },
  { code: "he", name: "עברית", rtl: true },
  { code: "fa", name: "فارسی", rtl: true },
  { code: "ur", name: "اردو", rtl: true },
  { code: "bn", name: "বাংলা", rtl: false },
  { code: "ta", name: "தமிழ்", rtl: false },
  { code: "te", name: "తెలుగు", rtl: false },
  { code: "mr", name: "मराठी", rtl: false },
  { code: "sw", name: "Kiswahili", rtl: false },
  { code: "fil", name: "Filipino", rtl: false },
  { code: "sk", name: "Slovenčina", rtl: false },
  { code: "bg", name: "Български", rtl: false },
  { code: "hr", name: "Hrvatski", rtl: false },
  { code: "ca", name: "Català", rtl: false },
];

export const RTL_LANGS = new Set(["ar", "he", "fa", "ur"]);

// All ISO 3166-1 countries/territories
export const COUNTRY_CODES = [
  "AF","AX","AL","DZ","AS","AD","AO","AI","AQ","AG","AR","AM","AW","AC","AU","AT","AZ",
  "BS","BH","BD","BB","BY","BE","BZ","BJ","BM","BT","BO","BA","BW","BV","BR","IO","VG",
  "BN","BG","BF","BI","KH","CM","CA","CV","BQ","KY","CF","TD","CL","CN","CX","CC","CO",
  "KM","CG","CD","CK","CR","CI","HR","CU","CW","CY","CZ","DK","DJ","DM","DO","EC","EG",
  "SV","GQ","ER","EE","SZ","ET","FK","FO","FJ","FI","FR","GF","PF","TF","GA","GM","GE",
  "DE","GH","GI","GR","GL","GD","GP","GU","GT","GG","GN","GW","GY","HT","HM","HN","HK",
  "HU","IS","IN","ID","IR","IQ","IE","IM","IL","IT","JM","JP","JE","JO","KZ","KE","KI",
  "XK","KW","KG","LA","LV","LB","LS","LR","LY","LI","LT","LU","MO","MG","MW","MY","MV",
  "ML","MT","MH","MQ","MR","MU","YT","MX","FM","MD","MC","MN","ME","MS","MA","MZ","MM",
  "NA","NR","NP","NL","NC","NZ","NI","NE","NG","NU","NF","KP","MK","MP","NO","OM","PK",
  "PW","PS","PA","PG","PY","PE","PH","PN","PL","PT","PR","QA","RE","RO","RU","RW","WS",
  "SM","ST","SA","SN","RS","SC","SL","SG","SX","SK","SI","SB","SO","ZA","GS","KR","SS",
  "ES","LK","BL","SH","KN","LC","MF","PM","VC","SD","SR","SJ","SE","CH","SY","TW","TJ",
  "TZ","TH","TL","TG","TK","TO","TT","TA","TN","TR","TM","TC","TV","UM","VI","UG","UA",
  "AE","GB","US","UY","UZ","VU","VA","VE","VN","WF","EH","YE","ZM","ZW"
];

export const COUNTRY_CURRENCY = {
  US:"USD",CA:"CAD",GB:"GBP",DE:"EUR",FR:"EUR",ES:"EUR",IT:"EUR",NL:"EUR",BE:"EUR",AT:"EUR",
  IE:"EUR",PT:"EUR",FI:"EUR",GR:"EUR",SK:"EUR",SI:"EUR",LV:"EUR",LT:"EUR",EE:"EUR",LU:"EUR",
  MT:"EUR",CY:"EUR",HR:"EUR",AD:"EUR",MC:"EUR",SM:"EUR",VA:"EUR",ME:"EUR",XK:"EUR",AX:"EUR",
  BL:"EUR",GF:"EUR",GP:"EUR",MF:"EUR",MQ:"EUR",PM:"EUR",RE:"EUR",YT:"EUR",TF:"EUR",
  MX:"MXN",BR:"BRL",AR:"ARS",CL:"CLP",CO:"COP",PE:"PEN",UY:"UYU",PY:"PYG",BO:"BOB",EC:"USD",
  VE:"VES",CR:"CRC",PA:"PAB",DO:"DOP",GT:"GTQ",HN:"HNL",NI:"NIO",SV:"USD",CU:"CUP",PR:"USD",
  JP:"JPY",KR:"KRW",CN:"CNY",TW:"TWD",HK:"HKD",MO:"MOP",IN:"INR",PK:"PKR",BD:"BDT",LK:"LKR",
  NP:"NPR",TH:"THB",VN:"VND",ID:"IDR",MY:"MYR",SG:"SGD",PH:"PHP",MM:"MMK",KH:"KHR",LA:"LAK",
  BN:"BND",AU:"AUD",NZ:"NZD",FJ:"FJD",PG:"PGK",CH:"CHF",LI:"CHF",SE:"SEK",NO:"NOK",SJ:"NOK",
  DK:"DKK",FO:"DKK",GL:"DKK",IS:"ISK",PL:"PLN",CZ:"CZK",HU:"HUF",RO:"RON",BG:"BGN",RS:"RSD",
  BA:"BAM",AL:"ALL",MK:"MKD",MD:"MDL",UA:"UAH",BY:"BYN",RU:"RUB",GE:"GEL",AM:"AMD",AZ:"AZN",
  KZ:"KZT",UZ:"UZS",KG:"KGS",TJ:"TJS",TM:"TMT",MN:"MNT",TR:"TRY",IL:"ILS",PS:"ILS",SA:"SAR",
  AE:"AED",QA:"QAR",KW:"KWD",BH:"BHD",OM:"OMR",JO:"JOD",LB:"LBP",EG:"EGP",MA:"MAD",DZ:"DZD",
  TN:"TND",LY:"LYD",IQ:"IQD",IR:"IRR",SY:"SYP",YE:"YER",AF:"AFN",ZA:"ZAR",NG:"NGN",KE:"KES",
  GH:"GHS",TZ:"TZS",UG:"UGX",ET:"ETB",RW:"RWF",SN:"XOF",CI:"XOF",BF:"XOF",ML:"XOF",NE:"XOF",
  TG:"XOF",BJ:"XOF",GW:"XOF",CM:"XAF",GA:"XAF",CG:"XAF",TD:"XAF",CF:"XAF",GQ:"XAF",AO:"AOA",
  MZ:"MZN",ZM:"ZMW",ZW:"ZWL",BW:"BWP",NA:"NAD",MU:"MUR",SC:"SCR",MG:"MGA",TN2:"TND"
};

// Static reference exchange rates from USD for display estimates only (checkout uses USD or store FX)
export const USD_RATES = {
  USD:1,EUR:0.92,GBP:0.79,CAD:1.39,AUD:1.53,NZD:1.68,MXN:19.8,BRL:5.75,JPY:151,KRW:1390,
  CNY:7.24,TWD:32.4,HKD:7.78,INR:84.5,SGD:1.34,CHF:0.88,SEK:10.7,NOK:11.0,DKK:6.88,PLN:4.02,
  CZK:23.4,HUF:378,RON:4.58,BGN:1.80,TRY:34.5,ILS:3.72,SAR:3.75,AED:3.67,QAR:3.64,KWD:0.31,
  BHD:0.38,OMR:0.38,EGP:49.5,ZAR:18.1,NGN:1650,KES:129,PHP:58.5,IDR:15800,MYR:4.45,THB:34.3,
  VND:25350,PKR:278,BDT:119,UAH:41.3,RUB:99,ARS:1010,CLP:970,COP:4380,PEN:3.76
};

export const AMAZON_DOMAIN_BY_COUNTRY = {
  US:"amazon.com",PR:"amazon.com",VI:"amazon.com",GU:"amazon.com",AS:"amazon.com",MP:"amazon.com",
  GB:"amazon.co.uk",IE:"amazon.co.uk",
  CA:"amazon.ca",
  DE:"amazon.de",AT:"amazon.de",CH:"amazon.de",LU:"amazon.de",LI:"amazon.de",
  FR:"amazon.fr",MC:"amazon.fr",
  ES:"amazon.es",AD:"amazon.es",
  IT:"amazon.it",SM:"amazon.it",VA:"amazon.it",
  NL:"amazon.nl",BE:"amazon.com.be",
  PL:"amazon.pl",SE:"amazon.se",
  JP:"amazon.co.jp",AU:"amazon.com.au",NZ:"amazon.com.au",
  IN:"amazon.in",SG:"amazon.sg",
  BR:"amazon.com.br",MX:"amazon.com.mx",
  AE:"amazon.ae",SA:"amazon.sa",TR:"amazon.com.tr",EG:"amazon.eg",ZA:"amazon.co.za"
};

export const TIMEZONE_TO_COUNTRY = {
  "America/New_York":"US","America/Detroit":"US","America/Chicago":"US","America/Denver":"US",
  "America/Phoenix":"US","America/Los_Angeles":"US","America/Anchorage":"US","Pacific/Honolulu":"US",
  "America/Toronto":"CA","America/Vancouver":"CA","America/Edmonton":"CA","America/Winnipeg":"CA","America/Halifax":"CA",
  "America/Mexico_City":"MX","America/Monterrey":"MX","America/Cancun":"MX","America/Tijuana":"MX",
  "America/Sao_Paulo":"BR","America/Rio_Branco":"BR","America/Fortaleza":"BR","America/Manaus":"BR",
  "America/Argentina/Buenos_Aires":"AR","America/Santiago":"CL","America/Bogota":"CO","America/Lima":"PE",
  "America/Caracas":"VE","America/Costa_Rica":"CR","America/Panama":"PA","America/Guatemala":"GT",
  "Europe/London":"GB","Europe/Dublin":"IE","Europe/Paris":"FR","Europe/Berlin":"DE","Europe/Munich":"DE",
  "Europe/Vienna":"AT","Europe/Zurich":"CH","Europe/Brussels":"BE","Europe/Amsterdam":"NL",
  "Europe/Madrid":"ES","Europe/Lisbon":"PT","Europe/Rome":"IT","Europe/Stockholm":"SE",
  "Europe/Oslo":"NO","Europe/Copenhagen":"DK","Europe/Helsinki":"FI","Europe/Warsaw":"PL",
  "Europe/Prague":"CZ","Europe/Budapest":"HU","Europe/Bucharest":"RO","Europe/Athens":"GR",
  "Europe/Sofia":"BG","Europe/Zagreb":"HR","Europe/Bratislava":"SK","Europe/Istanbul":"TR",
  "Europe/Kyiv":"UA","Europe/Kiev":"UA","Europe/Moscow":"RU",
  "Asia/Tokyo":"JP","Asia/Seoul":"KR","Asia/Shanghai":"CN","Asia/Hong_Kong":"HK","Asia/Taipei":"TW",
  "Asia/Singapore":"SG","Asia/Bangkok":"TH","Asia/Ho_Chi_Minh":"VN","Asia/Jakarta":"ID","Asia/Kuala_Lumpur":"MY",
  "Asia/Manila":"PH","Asia/Kolkata":"IN","Asia/Calcutta":"IN","Asia/Karachi":"PK","Asia/Dhaka":"BD",
  "Asia/Riyadh":"SA","Asia/Dubai":"AE","Asia/Jerusalem":"IL","Asia/Tel_Aviv":"IL","Asia/Tehran":"IR",
  "Africa/Cairo":"EG","Africa/Johannesburg":"ZA","Africa/Lagos":"NG","Africa/Nairobi":"KE","Africa/Casablanca":"MA",
  "Australia/Sydney":"AU","Australia/Melbourne":"AU","Australia/Brisbane":"AU","Australia/Perth":"AU",
  "Pacific/Auckland":"NZ"
};

export const UI_STRINGS = {
  en: {
    brand: "Man Of Tech LLC",
    navProducts: "Products",
    navSoftware: "Software & AI",
    navBooks: "Books",
    navPrints: "3D Prints",
    navSupport: "Support",
    navPrivacy: "Privacy",
    navTerms: "Terms",
    navRefunds: "Refunds",
    regionBanner: "Your default region & language",
    countryLabel: "Country",
    languageLabel: "Language",
    eyebrow: "Official Catalog · Free Worldwide Access",
    heroTitle: "Software, AI Tools, Books & Architectural 3D Prints",
    heroBody: "Every product from Man Of Tech LLC in one permanent, non-Google, free-hosted storefront—localized for your language and country by default.",
    ctaBrowse: "Browse All Products",
    ctaSupport: "Customer Support",
    statSoftware: "Software, Apps & Plugins",
    statBooks: "Live Digital Books & Bundles",
    statPrints: "Original 3D Printed SKUs",
    statGlobal: "Languages & Countries Supported",
    tabAll: "All Products",
    tabSoftware: "Software, AI & Plugins",
    tabBooks: "Books & Bibles",
    tabPrints: "3D Printed Hardware",
    searchPlaceholder: "Search products, languages, SKUs, or platforms...",
    priorityToggle: "Prioritize my language & country first",
    allCategories: "All categories",
    languageFilterAll: "All product languages",
    matchesLocale: "Matches your language",
    shipsTo: "Available in",
    liveBadge: "Live",
    inStockBadge: "In Stock · Ships Fast",
    upcomingBadge: "Phase 2 Upcoming",
    freeLabel: "Free",
    estLocal: "Approx. local currency:",
    loadMore: "Show more products",
    noResults: "No products matched your filter. Try clearing the search box or showing all languages.",
    orderPrint: "Order / Quote",
    buyDigital: "Get Product",
    viewCart: "3D Print Order Cart",
    supportTitle: "Customer Support",
    privacyTitle: "Privacy Policy",
    termsTitle: "Terms of Service",
    refundsTitle: "Refund, Cancellation & Shipping Policy",
  },
  es: {
    brand: "Man Of Tech LLC",
    navProducts: "Productos",
    navSoftware: "Software e IA",
    navBooks: "Libros",
    navPrints: "Impresiones 3D",
    navSupport: "Soporte",
    navPrivacy: "Privacidad",
    navTerms: "Términos",
    navRefunds: "Reembolsos",
    regionBanner: "Tu región e idioma predeterminados",
    countryLabel: "País",
    languageLabel: "Idioma",
    eyebrow: "Catálogo Oficial · Acceso Global",
    heroTitle: "Software, Herramientas de IA, Libros e Impresiones 3D",
    heroBody: "Todos los productos de Man Of Tech LLC en una tienda permanente, gratuita y fuera de Google, adaptada a tu idioma y país de forma predeterminada.",
    ctaBrowse: "Ver Todos los Productos",
    ctaSupport: "Soporte al Cliente",
    statSoftware: "Software, Apps y Plugins",
    statBooks: "Libros y Bibliotecas Digitales",
    statPrints: "Productos 3D Originales",
    statGlobal: "Idiomas y Países Compatibles",
    tabAll: "Todos los Productos",
    tabSoftware: "Software e IA",
    tabBooks: "Libros y Biblias",
    tabPrints: "Impresiones 3D",
    searchPlaceholder: "Buscar productos, idiomas, SKU o plataformas...",
    priorityToggle: "Mostrar primero mi idioma y país",
    allCategories: "Todas las categorías",
    languageFilterAll: "Todos los idiomas",
    matchesLocale: "Disponible en tu idioma",
    shipsTo: "Disponible en",
    liveBadge: "Disponible",
    inStockBadge: "En Stock · Envío Rápido",
    upcomingBadge: "Fase 2 Próximamente",
    freeLabel: "Gratis",
    estLocal: "Moneda local aprox.:",
    loadMore: "Mostrar más productos",
    noResults: "No se encontraron productos. Prueba limpiar la búsqueda o mostrar todos los idiomas.",
    orderPrint: "Pedir / Cotizar",
    buyDigital: "Obtener Producto",
    viewCart: "Carrito de Impresión 3D",
    supportTitle: "Soporte al Cliente",
    privacyTitle: "Política de Privacidad",
    termsTitle: "Términos de Servicio",
    refundsTitle: "Política de Reembolsos y Envíos",
  },
  fr: {
    navProducts: "Produits", navSoftware: "Logiciels & IA", navBooks: "Livres", navPrints: "Impressions 3D",
    navSupport: "Support", navPrivacy: "Confidentialité", navTerms: "Conditions", navRefunds: "Remboursements",
    regionBanner: "Votre région et langue par défaut", countryLabel: "Pays", languageLabel: "Langue",
    eyebrow: "Catalogue Officiel · Accès Mondial",
    heroTitle: "Logiciels, Outils IA, Livres & Impressions 3D",
    heroBody: "Tous les produits de Man Of Tech LLC sur une boutique permanente, gratuite et indépendante, adaptée par défaut à votre langue et votre pays.",
    ctaBrowse: "Parcourir les Produits", ctaSupport: "Service Client",
    tabAll: "Tous les Produits", tabSoftware: "Logiciels & IA", tabBooks: "Livres & Bibles", tabPrints: "Impressions 3D",
    searchPlaceholder: "Rechercher des produits, langues, SKU...", priorityToggle: "Afficher ma langue et mon pays en premier",
    allCategories: "Toutes les catégories", languageFilterAll: "Toutes les langues",
    matchesLocale: "Dans votre langue", shipsTo: "Disponible en", liveBadge: "Disponible",
    inStockBadge: "En Stock", upcomingBadge: "Phase 2 À venir", freeLabel: "Gratuit",
    estLocal: "Devise locale approx. :", loadMore: "Afficher plus", buyDigital: "Accéder", orderPrint: "Commander",
    viewCart: "Panier 3D", supportTitle: "Service Client", privacyTitle: "Politique de Confidentialité",
    termsTitle: "Conditions d'Utilisation", refundsTitle: "Remboursements et Livraison"
  },
  de: {
    navProducts: "Produkte", navSoftware: "Software & KI", navBooks: "Bücher", navPrints: "3D-Drucke",
    navSupport: "Support", navPrivacy: "Datenschutz", navTerms: "AGB", navRefunds: "Rückgaben",
    regionBanner: "Ihre Standardregion & Sprache", countryLabel: "Land", languageLabel: "Sprache",
    eyebrow: "Offizieller Katalog · Weltweit Kostenlos",
    heroTitle: "Software, KI-Tools, Bücher & 3D-gedruckte Hardware",
    heroBody: "Alle Produkte von Man Of Tech LLC auf einer dauerhaft kostenlosen, unabhängigen Website – standardmäßig angepasst an Ihre Sprache und Ihr Land.",
    ctaBrowse: "Alle Produkte ansehen", ctaSupport: "Kundensupport",
    tabAll: "Alle Produkte", tabSoftware: "Software & KI", tabBooks: "Bücher & Bibeln", tabPrints: "3D-Druck-Hardware",
    searchPlaceholder: "Produkte, Sprachen, SKUs suchen...", priorityToggle: "Meine Sprache & Region zuerst",
    allCategories: "Alle Kategorien", languageFilterAll: "Alle Sprachen",
    matchesLocale: "In Ihrer Sprache", shipsTo: "Verfügbar in", liveBadge: "Live",
    inStockBadge: "Auf Lager", upcomingBadge: "Phase 2 Demnächst", freeLabel: "Kostenlos",
    estLocal: "Ca. Landeswährung:", loadMore: "Mehr anzeigen", buyDigital: "Produkt öffnen", orderPrint: "Bestellen",
    viewCart: "3D-Warenkorb", supportTitle: "Kundensupport", privacyTitle: "Datenschutzerklärung",
    termsTitle: "Nutzungsbedingungen", refundsTitle: "Widerruf & Versand"
  },
  "pt-BR": {
    navProducts: "Produtos", navSoftware: "Software e IA", navBooks: "Livros", navPrints: "Impressões 3D",
    navSupport: "Suporte", navPrivacy: "Privacidade", navTerms: "Termos", navRefunds: "Reembolsos",
    regionBanner: "Sua região e idioma padrão", countryLabel: "País", languageLabel: "Idioma",
    eyebrow: "Catálogo Oficial · Acesso Global",
    heroTitle: "Software, Ferramentas de IA, Livros e Impressões 3D",
    heroBody: "Todos os produtos da Man Of Tech LLC em um site gratuito, permanente e independente, exibido no seu idioma e país por padrão.",
    ctaBrowse: "Ver Todos os Produtos", ctaSupport: "Suporte ao Cliente",
    tabAll: "Todos os Produtos", tabSoftware: "Software e IA", tabBooks: "Livros e Bíblias", tabPrints: "Impressões 3D",
    searchPlaceholder: "Buscar produtos, idiomas, SKUs...", priorityToggle: "Priorizar meu idioma e país",
    allCategories: "Todas as categorias", languageFilterAll: "Todos os idiomas",
    matchesLocale: "No seu idioma", shipsTo: "Disponível em", liveBadge: "Ativo",
    inStockBadge: "Em Estoque", upcomingBadge: "Fase 2 Em breve", freeLabel: "Grátis",
    estLocal: "Moeda local aprox.:", loadMore: "Mostrar mais", buyDigital: "Acessar", orderPrint: "Pedir / Orçar",
    viewCart: "Carrinho 3D", supportTitle: "Suporte ao Cliente", privacyTitle: "Política de Privacidade",
    termsTitle: "Termos de Serviço", refundsTitle: "Reembolso e Envio"
  },
  it: {
    navProducts: "Prodotti", navSoftware: "Software e IA", navBooks: "Libri", navPrints: "Stampe 3D",
    navSupport: "Supporto", navPrivacy: "Privacy", navTerms: "Termini", navRefunds: "Rimborsi",
    regionBanner: "Regione e lingua predefinite", countryLabel: "Paese", languageLabel: "Lingua",
    eyebrow: "Catalogo Ufficiale · Accesso Globale",
    heroTitle: "Software, Strumenti IA, Libri e Stampe 3D",
    heroBody: "Tutti i prodotti di Man Of Tech LLC in un sito permanente e gratuito, localizzato per la tua lingua e il tuo paese.",
    ctaBrowse: "Esplora i Prodotti", ctaSupport: "Assistenza Clienti",
    tabAll: "Tutti i Prodotti", tabSoftware: "Software e IA", tabBooks: "Libri e Bibbie", tabPrints: "Stampe 3D",
    searchPlaceholder: "Cerca prodotti, lingue, SKU...", priorityToggle: "Mostra prima la mia lingua e paese",
    allCategories: "Tutte le categorie", languageFilterAll: "Tutte le lingue",
    matchesLocale: "Nella tua lingua", shipsTo: "Disponibile in", liveBadge: "Attivo",
    inStockBadge: "Disponibile", upcomingBadge: "Fase 2 In arrivo", freeLabel: "Gratuito",
    estLocal: "Valuta locale stimata:", loadMore: "Mostra altri", buyDigital: "Apri", orderPrint: "Ordina / Preventivo",
    viewCart: "Carrello 3D", supportTitle: "Assistenza Clienti", privacyTitle: "Informativa sulla Privacy",
    termsTitle: "Termini di Servizio", refundsTitle: "Rimborsi e Spedizioni"
  },
  ja: {
    navProducts: "製品一覧", navSoftware: "ソフトウェア・AI", navBooks: "書籍", navPrints: "3Dプリント",
    navSupport: "サポート", navPrivacy: "プライバシー", navTerms: "利用規約", navRefunds: "返金・配送",
    regionBanner: "現在の地域と言語設定", countryLabel: "国・地域", languageLabel: "言語",
    eyebrow: "公式カタログ · 全世界対応",
    heroTitle: "ソフトウェア・AIツール・電子書籍・3Dプリント製品",
    heroBody: "Man Of Tech LLCの全製品を永久無料の独立サイトに掲載。お使いの言語と国に合わせて自動表示します。",
    ctaBrowse: "すべての製品を見る", ctaSupport: "カスタマーサポート",
    tabAll: "すべて", tabSoftware: "ソフトウェア・AI", tabBooks: "書籍・聖書", tabPrints: "3Dプリント製品",
    searchPlaceholder: "製品名、言語、SKUを検索...", priorityToggle: "自分の言語と国を優先表示",
    allCategories: "すべてのカテゴリ", languageFilterAll: "すべての言語",
    matchesLocale: "お使いの言語に対応", shipsTo: "対応地域:", liveBadge: "公開中",
    inStockBadge: "在庫あり", upcomingBadge: "第2弾 近日公開", freeLabel: "無料",
    estLocal: "現地通貨目安:", loadMore: "さらに表示", buyDigital: "入手する", orderPrint: "注文・見積",
    viewCart: "3Dカート", supportTitle: "カスタマーサポート", privacyTitle: "プライバシーポリシー",
    termsTitle: "利用規約", refundsTitle: "返金・配送ポリシー"
  },
  ko: {
    navProducts: "제품", navSoftware: "소프트웨어 및 AI", navBooks: "도서", navPrints: "3D 프린팅",
    navSupport: "고객지원", navPrivacy: "개인정보처리방침", navTerms: "이용약관", navRefunds: "환불 및 배송",
    regionBanner: "기본 지역 및 언어", countryLabel: "국가", languageLabel: "언어",
    eyebrow: "공식 카탈로그 · 글로벌 무료 접속",
    heroTitle: "소프트웨어, AI 도구, 도서 및 3D 프린팅 제품",
    heroBody: "Man Of Tech LLC의 모든 제품을 영구 무료 독립 웹사이트에서 사용자 언어와 국가에 맞게 기본 제공합니다.",
    ctaBrowse: "모든 제품 보기", ctaSupport: "고객지원",
    tabAll: "전체 제품", tabSoftware: "소프트웨어 & AI", tabBooks: "도서 및 성경", tabPrints: "3D 프린트 하드웨어",
    searchPlaceholder: "제품, 언어, SKU 검색...", priorityToggle: "내 언어 및 국가 우선 표시",
    allCategories: "모든 카테고리", languageFilterAll: "모든 언어",
    matchesLocale: "내 언어 지원", shipsTo: "지원 국가:", liveBadge: "출시됨",
    inStockBadge: "재고 있음", upcomingBadge: "2단계 출시 예정", freeLabel: "무료",
    estLocal: "현지 통화 예상:", loadMore: "더 보기", buyDigital: "바로가기", orderPrint: "주문 / 문의",
    viewCart: "3D 장바구니", supportTitle: "고객지원", privacyTitle: "개인정보처리방침",
    termsTitle: "이용약관", refundsTitle: "환불 및 배송 정책"
  },
  "zh-Hans": {
    navProducts: "产品", navSoftware: "软件与AI", navBooks: "图书", navPrints: "3D打印产品",
    navSupport: "客户支持", navPrivacy: "隐私政策", navTerms: "服务条款", navRefunds: "退款与配送",
    regionBanner: "您的默认地区和语言", countryLabel: "国家/地区", languageLabel: "语言",
    eyebrow: "官方目录 · 全球免费访问",
    heroTitle: "软件、AI工具、电子书与精密3D打印产品",
    heroBody: "Man Of Tech LLC 全部产品永久免费托管展示，默认按您的语言和国家/地区呈现。",
    ctaBrowse: "浏览全部产品", ctaSupport: "客户支持",
    tabAll: "全部产品", tabSoftware: "软件与AI", tabBooks: "图书与圣经", tabPrints: "3D打印硬件",
    searchPlaceholder: "搜索产品、语言、SKU或平台...", priorityToggle: "优先显示我的语言和地区",
    allCategories: "全部分类", languageFilterAll: "全部语言",
    matchesLocale: "支持您的语言", shipsTo: "支持地区:", liveBadge: "已上线",
    inStockBadge: "现货", upcomingBadge: "第二阶段即将上线", freeLabel: "免费",
    estLocal: "当地货币约:", loadMore: "显示更多", buyDigital: "获取产品", orderPrint: "订购 / 询价",
    viewCart: "3D打印购物车", supportTitle: "客户支持", privacyTitle: "隐私政策",
    termsTitle: "服务条款", refundsTitle: "退款、取消与配送政策"
  },
  "zh-Hant": {
    navProducts: "產品", navSoftware: "軟體與AI", navBooks: "圖書", navPrints: "3D列印產品",
    navSupport: "客戶支援", navPrivacy: "隱私權政策", navTerms: "服務條款", navRefunds: "退款與配送",
    regionBanner: "您的預設地區與語言", countryLabel: "國家/地區", languageLabel: "語言",
    eyebrow: "官方目錄 · 全球免費存取",
    heroTitle: "軟體、AI工具、電子書與精密3D列印產品",
    heroBody: "Man Of Tech LLC 全部產品永久免費託管展示，預設依您的語言與國家/地區呈現。",
    ctaBrowse: "瀏覽全部產品", ctaSupport: "客戶支援",
    tabAll: "全部產品", tabSoftware: "軟體與AI", tabBooks: "圖書與聖經", tabPrints: "3D列印硬體",
    searchPlaceholder: "搜尋產品、語言、SKU或平台...", priorityToggle: "優先顯示我的語言與地區",
    allCategories: "全部分類", languageFilterAll: "全部語言",
    matchesLocale: "支援您的語言", shipsTo: "支援地區:", liveBadge: "已上線",
    inStockBadge: "現貨", upcomingBadge: "第二階段即將推出", freeLabel: "免費",
    estLocal: "當地貨幣約:", loadMore: "顯示更多", buyDigital: "前往取得", orderPrint: "訂購 / 詢價",
    viewCart: "3D列印購物車", supportTitle: "客戶支援", privacyTitle: "隱私權政策",
    termsTitle: "服務條款", refundsTitle: "退款、取消與配送政策"
  },
  ar: {
    navProducts: "المنتجات", navSoftware: "البرمجيات والذكاء الاصطناعي", navBooks: "الكتب", navPrints: "منتجات 3D",
    navSupport: "الدعم", navPrivacy: "الخصوصية", navTerms: "الشروط", navRefunds: "الاسترداد والشحن",
    regionBanner: "المنطقة واللغة الافتراضية", countryLabel: "البلد", languageLabel: "اللغة",
    eyebrow: "الكتالوج الرسمي · وصول عالمي مجاني",
    heroTitle: "البرمجيات وأدوات الذكاء الاصطناعي والكتب والمطبوعات ثلاثية الأبعاد",
    heroBody: "جميع منتجات Man Of Tech LLC في موقع دائم ومجاني ومستقل عن Google، معروض بلغتك وبلدك افتراضياً.",
    ctaBrowse: "تصفح جميع المنتجات", ctaSupport: "دعم العملاء",
    tabAll: "كل المنتجات", tabSoftware: "البرمجيات والذكاء الاصطناعي", tabBooks: "الكتب", tabPrints: "منتجات الطباعة 3D",
    searchPlaceholder: "ابحث عن المنتجات أو اللغات أو الرموز...", priorityToggle: "عرض لغتي وبلدي أولاً",
    allCategories: "جميع الفئات", languageFilterAll: "جميع اللغات",
    matchesLocale: "متاح بلغتك", shipsTo: "متاح في", liveBadge: "متاح",
    inStockBadge: "متوفر للشحن", upcomingBadge: "المرحلة الثانية قريباً", freeLabel: "مجاني",
    estLocal: "العملة المحلية التقريبية:", loadMore: "عرض المزيد", buyDigital: "عرض المنتج", orderPrint: "طلب / تسعير",
    viewCart: "سلة الطباعة 3D", supportTitle: "دعم العملاء", privacyTitle: "سياسة الخصوصية",
    termsTitle: "شروط الخدمة", refundsTitle: "سياسة الاسترداد والشحن"
  },
  hi: {
    navProducts: "उत्पाद", navSoftware: "सॉफ़्टवेयर और AI", navBooks: "पुस्तकें", navPrints: "3D प्रिंट्स",
    navSupport: "सहायता", navPrivacy: "गोपनीयता", navTerms: "शर्तें", navRefunds: "रिफंड और शिपिंग",
    regionBanner: "आपका डिफ़ॉल्ट क्षेत्र और भाषा", countryLabel: "देश", languageLabel: "भाषा",
    eyebrow: "आधिकारिक कैटलॉग · वैश्विक पहुँच",
    heroTitle: "सॉफ़्टवेयर, AI टूल्स, पुस्तकें और 3D प्रिंटेड हार्डवेयर",
    heroBody: "Man Of Tech LLC के सभी उत्पाद स्थायी, मुफ़्त और स्वतंत्र वेबसाइट पर, आपकी भाषा और देश के अनुसार।",
    ctaBrowse: "सभी उत्पाद देखें", ctaSupport: "ग्राहक सहायता",
    tabAll: "सभी उत्पाद", tabSoftware: "सॉफ़्टवेयर और AI", tabBooks: "पुस्तकें", tabPrints: "3D प्रिंट्स",
    searchPlaceholder: "उत्पाद, भाषा या SKU खोजें...", priorityToggle: "मेरी भाषा और देश को प्राथमिकता दें",
    allCategories: "सभी श्रेणियाँ", languageFilterAll: "सभी भाषाएँ",
    matchesLocale: "आपकी भाषा में", shipsTo: "उपलब्ध:", liveBadge: "लाइव",
    inStockBadge: "स्टॉक में", upcomingBadge: "जल्द आ रहा है", freeLabel: "मुफ़्त",
    estLocal: "अनुमानित स्थानीय मुद्रा:", loadMore: "और दिखाएँ", buyDigital: "उत्पाद देखें", orderPrint: "ऑर्डर करें",
    viewCart: "3D कार्ट", supportTitle: "ग्राहक सहायता", privacyTitle: "गोपनीयता नीति",
    termsTitle: "सेवा की शर्तें", refundsTitle: "रिफंड और शिपिंग नीति"
  },
  ru: {
    navProducts: "Продукты", navSoftware: "ПО и ИИ", navBooks: "Книги", navPrints: "3D-печать",
    navSupport: "Поддержка", navPrivacy: "Конфиденциальность", navTerms: "Условия", navRefunds: "Возвраты",
    regionBanner: "Ваш регион и язык по умолчанию", countryLabel: "Страна", languageLabel: "Язык",
    eyebrow: "Официальный каталог · Доступ по всему миру",
    heroTitle: "Программы, ИИ-инструменты, книги и 3D-изделия",
    heroBody: "Все продукты Man Of Tech LLC на бесплатном постоянном сайте с автоматической локализацией для вашего языка и страны.",
    ctaBrowse: "Все продукты", ctaSupport: "Поддержка клиентов",
    tabAll: "Все", tabSoftware: "ПО и ИИ", tabBooks: "Книги", tabPrints: "3D-печать",
    searchPlaceholder: "Поиск продуктов, языков, SKU...", priorityToggle: "Сначала мой язык и страна",
    allCategories: "Все категории", languageFilterAll: "Все языки",
    matchesLocale: "На вашем языке", shipsTo: "Доступно:", liveBadge: "Доступно",
    inStockBadge: "В наличии", upcomingBadge: "Скоро", freeLabel: "Бесплатно",
    estLocal: "Примерно в вашей валюте:", loadMore: "Показать ещё", buyDigital: "Открыть", orderPrint: "Заказать",
    viewCart: "Корзина 3D", supportTitle: "Поддержка клиентов", privacyTitle: "Политика конфиденциальности",
    termsTitle: "Условия использования", refundsTitle: "Политика возврата и доставки"
  },
  uk: {
    navProducts: "Продукти", navSoftware: "ПЗ та ШІ", navBooks: "Книги", navPrints: "3D-друк",
    navSupport: "Підтримка", navPrivacy: "Конфіденційність", navTerms: "Умови", navRefunds: "Повернення",
    regionBanner: "Ваш регіон і мова за замовчуванням", countryLabel: "Країна", languageLabel: "Мова",
    heroTitle: "Програми, ШІ-інструменти, книги та 3D-вироби",
    ctaBrowse: "Усі продукти", ctaSupport: "Підтримка", freeLabel: "Безкоштовно"
  },
  nl: {
    navProducts: "Producten", navSoftware: "Software & AI", navBooks: "Boeken", navPrints: "3D-prints",
    navSupport: "Ondersteuning", navPrivacy: "Privacy", navTerms: "Voorwaarden", navRefunds: "Retourbeleid",
    regionBanner: "Standaardregio & taal", countryLabel: "Land", languageLabel: "Taal",
    heroTitle: "Software, AI-tools, Boeken & 3D-geprinte hardware",
    ctaBrowse: "Alle producten", ctaSupport: "Klantenservice", freeLabel: "Gratis"
  },
  tr: {
    navProducts: "Ürünler", navSoftware: "Yazılım & YZ", navBooks: "Kitaplar", navPrints: "3D Baskılar",
    navSupport: "Destek", navPrivacy: "Gizlilik", navTerms: "Koşullar", navRefunds: "İadeler",
    regionBanner: "Varsayılan bölge ve diliniz", countryLabel: "Ülke", languageLabel: "Dil",
    heroTitle: "Yazılım, Yapay Zeka Araçları, Kitaplar ve 3D Baskılar",
    ctaBrowse: "Tüm Ürünleri Gör", ctaSupport: "Müşteri Desteği", freeLabel: "Ücretsiz"
  },
  pl: {
    navProducts: "Produkty", navSoftware: "Oprogramowanie i AI", navBooks: "Książki", navPrints: "Druki 3D",
    navSupport: "Pomoc", navPrivacy: "Prywatność", navTerms: "Regulamin", navRefunds: "Zwroty",
    regionBanner: "Twój domyślny region i język", countryLabel: "Kraj", languageLabel: "Język",
    heroTitle: "Oprogramowanie, narzędzia AI, książki i wydruki 3D",
    ctaBrowse: "Przeglądaj produkty", ctaSupport: "Obsługa klienta", freeLabel: "Bezpłatnie"
  },
  vi: {
    navProducts: "Sản phẩm", navSoftware: "Phần mềm & AI", navBooks: "Sách", navPrints: "In 3D",
    navSupport: "Hỗ trợ", navPrivacy: "Quyền riêng tư", navTerms: "Điều khoản", navRefunds: "Hoàn tiền",
    regionBanner: "Quốc gia & ngôn ngữ mặc định", countryLabel: "Quốc gia", languageLabel: "Ngôn ngữ",
    heroTitle: "Phần mềm, Công cụ AI, Sách & Sản phẩm In 3D", ctaBrowse: "Xem sản phẩm", ctaSupport: "Hỗ trợ", freeLabel: "Miễn phí"
  },
  th: {
    navProducts: "สินค้า", navSoftware: "ซอฟต์แวร์และ AI", navBooks: "หนังสือ", navPrints: "งานพิมพ์ 3D",
    navSupport: "ช่วยเหลือ", navPrivacy: "ความเป็นส่วนตัว", navTerms: "ข้อกำหนด", navRefunds: "การคืนเงิน",
    countryLabel: "ประเทศ", languageLabel: "ภาษา", ctaBrowse: "ดูสินค้าทั้งหมด", ctaSupport: "ฝ่ายสนับสนุน", freeLabel: "ฟรี"
  },
  id: {
    navProducts: "Produk", navSoftware: "Perangkat Lunak & AI", navBooks: "Buku", navPrints: "Cetakan 3D",
    navSupport: "Dukungan", navPrivacy: "Privasi", navTerms: "Ketentuan", navRefunds: "Pengembalian",
    countryLabel: "Negara", languageLabel: "Bahasa", ctaBrowse: "Lihat Produk", ctaSupport: "Bantuan", freeLabel: "Gratis"
  },
  ms: { navProducts: "Produk", navSupport: "Sokongan", navPrivacy: "Privasi", navTerms: "Terma", countryLabel: "Negara", languageLabel: "Bahasa", freeLabel: "Percuma" },
  sv: { navProducts: "Produkter", navSupport: "Support", navPrivacy: "Integritet", navTerms: "Villkor", countryLabel: "Land", languageLabel: "Språk", freeLabel: "Gratis" },
  da: { navProducts: "Produkter", navSupport: "Support", navPrivacy: "Privatliv", navTerms: "Vilkår", countryLabel: "Land", languageLabel: "Sprog", freeLabel: "Gratis" },
  fi: { navProducts: "Tuotteet", navSupport: "Tuki", navPrivacy: "Tietosuoja", navTerms: "Ehdot", countryLabel: "Maa", languageLabel: "Kieli", freeLabel: "Ilmainen" },
  no: { navProducts: "Produkter", navSupport: "Støtte", navPrivacy: "Personvern", navTerms: "Vilkår", countryLabel: "Land", languageLabel: "Språk", freeLabel: "Gratis" },
  cs: { navProducts: "Produkty", navSupport: "Podpora", navPrivacy: "Soukromí", navTerms: "Podmínky", countryLabel: "Země", languageLabel: "Jazyk", freeLabel: "Zdarma" },
  ro: { navProducts: "Produse", navSupport: "Suport", navPrivacy: "Confidențialitate", navTerms: "Termeni", countryLabel: "Țară", languageLabel: "Limbă", freeLabel: "Gratuit" },
  el: { navProducts: "Προϊόντα", navSupport: "Υποστήριξη", navPrivacy: "Απόρρητο", navTerms: "Όροι", countryLabel: "Χώρα", languageLabel: "Γλώσσα", freeLabel: "Δωρεάν" },
  hu: { navProducts: "Termékek", navSupport: "Támogatás", navPrivacy: "Adatvédelem", navTerms: "Feltételek", countryLabel: "Ország", languageLabel: "Nyelv", freeLabel: "Ingyenes" },
  he: { navProducts: "מוצרים", navSupport: "תמיכה", navPrivacy: "פרטיות", navTerms: "תנאים", countryLabel: "מדינה", languageLabel: "שפה", freeLabel: "חינם" },
  fa: { navProducts: "محصولات", navSupport: "پشتیبانی", navPrivacy: "حریم خصوصی", navTerms: "شرایط", countryLabel: "کشور", languageLabel: "زبان", freeLabel: "رایگان" },
  ur: { navProducts: "مصنوعات", navSupport: "مدد", navPrivacy: "رازداری", navTerms: "شرائط", countryLabel: "ملک", languageLabel: "زبان", freeLabel: "مفت" },
  bn: { navProducts: "পণ্য", navSupport: "সহায়তা", navPrivacy: "গোপনীয়তা", navTerms: "শর্তাবলী", countryLabel: "দেশ", languageLabel: "ভাষা", freeLabel: "বিনামূল্যে" },
  ta: { navProducts: "தயாரிப்புகள்", navSupport: "ஆதரவு", navPrivacy: "தனியுரிமை", navTerms: "விதிமுறைகள்", countryLabel: "நாடு", languageLabel: "மொழி", freeLabel: "இலவசம்" },
  te: { navProducts: "ఉత్పత్తులు", navSupport: "సహాయం", navPrivacy: "గోప్యత", navTerms: "నిబంధనలు", countryLabel: "దేశం", languageLabel: "భాష", freeLabel: "ఉచితం" },
  mr: { navProducts: "उत्पादने", navSupport: "सहाय्य", navPrivacy: "गोपनीयता", navTerms: "अटी", countryLabel: "देश", languageLabel: "भाषा", freeLabel: "मोफत" },
  sw: { navProducts: "Bidhaa", navSupport: "Msaada", navPrivacy: "Faragha", navTerms: "Masharti", countryLabel: "Nchi", languageLabel: "Lugha", freeLabel: "Bure" },
  fil: { navProducts: "Mga Produkto", navSupport: "Suporta", navPrivacy: "Pagkapribado", navTerms: "Mga Tuntunin", countryLabel: "Bansa", languageLabel: "Wika", freeLabel: "Libre" },
  sk: { navProducts: "Produkty", navSupport: "Podpora", navPrivacy: "Súkromie", navTerms: "Podmienky", countryLabel: "Krajina", languageLabel: "Jazyk", freeLabel: "Zadarmo" },
  bg: { navProducts: "Продукти", navSupport: "Поддръжка", navPrivacy: "Поверителност", navTerms: "Условия", countryLabel: "Държава", languageLabel: "Език", freeLabel: "Безплатно" },
  hr: { navProducts: "Proizvodi", navSupport: "Podrška", navPrivacy: "Privatnost", navTerms: "Uvjeti", countryLabel: "Država", languageLabel: "Jezik", freeLabel: "Besplatno" },
  ca: { navProducts: "Productes", navSupport: "Suport", navPrivacy: "Privadesa", navTerms: "Condicions", countryLabel: "País", languageLabel: "Idioma", freeLabel: "Gratuït" },
};

// Map es-419 -> es fallback, pt -> pt-BR fallback, then en
export function t(lang, key) {
  const dict = UI_STRINGS[lang];
  if (dict && dict[key]) return dict[key];
  const base = lang.split("-")[0];
  if (UI_STRINGS[base] && UI_STRINGS[base][key]) return UI_STRINGS[base][key];
  if (lang === "pt" && UI_STRINGS["pt-BR"]?.[key]) return UI_STRINGS["pt-BR"][key];
  return UI_STRINGS.en[key] || key;
}

export function matchLanguageCode(raw) {
  if (!raw) return "en";
  const norm = raw.trim();
  const exact = LANGUAGES.find((l) => l.code.toLowerCase() === norm.toLowerCase());
  if (exact) return exact.code;
  const lower = norm.toLowerCase();
  if (lower.startsWith("zh-tw") || lower.startsWith("zh-hk") || lower.startsWith("zh-hant")) return "zh-Hant";
  if (lower.startsWith("zh")) return "zh-Hans";
  if (lower === "pt-br") return "pt-BR";
  if (lower.startsWith("es-") && lower !== "es-es") return "es-419";
  if (lower === "nb" || lower === "nn") return "no";
  if (lower === "tl") return "fil";
  const base = lower.split("-")[0];
  const byBase = LANGUAGES.find((l) => l.code.toLowerCase() === base);
  return byBase ? byBase.code : "en";
}

export function detectDefaultRegionAndLanguage() {
  const params = new URLSearchParams(window.location.search);
  const urlLang = params.get("lang");
  const urlCountry = params.get("country");
  const savedLang = localStorage.getItem("mot_lang");
  const savedCountry = localStorage.getItem("mot_country");

  const browserLangs = (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || "en-US"]);
  const primary = browserLangs[0] || "en-US";
  const lang = matchLanguageCode(urlLang || savedLang || primary);

  let country = (urlCountry || savedCountry || "").toUpperCase();
  if (!COUNTRY_CODES.includes(country)) {
    // Try extracting region from browser locale tag (e.g., es-MX -> MX)
    for (const tag of browserLangs) {
      const parts = tag.split(/[-_]/);
      const maybeRegion = parts.find((p) => p.length === 2 && p === p.toUpperCase() && COUNTRY_CODES.includes(p));
      if (maybeRegion) {
        country = maybeRegion;
        break;
      }
      if (parts.length >= 2 && parts[parts.length - 1].length === 2) {
        const up = parts[parts.length - 1].toUpperCase();
        if (COUNTRY_CODES.includes(up)) {
          country = up;
          break;
        }
      }
    }
  }
  if (!COUNTRY_CODES.includes(country)) {
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (tz && TIMEZONE_TO_COUNTRY[tz]) country = TIMEZONE_TO_COUNTRY[tz];
    } catch {
      // ignore
    }
  }
  if (!COUNTRY_CODES.includes(country)) country = "US";

  return { lang, country };
}

export function getCountryName(code, lang) {
  try {
    const dn = new Intl.DisplayNames([lang, "en"], { type: "region" });
    return dn.of(code) || code;
  } catch {
    return code;
  }
}

export function getCurrencyForCountry(country) {
  return COUNTRY_CURRENCY[country] || "USD";
}

export function formatPrice(priceUsd, country, lang) {
  if (!priceUsd || priceUsd <= 0) {
    return { primary: t(lang, "freeLabel"), estimate: "" };
  }
  const usdStr = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(priceUsd) + " USD";
  const cur = getCurrencyForCountry(country);
  if (cur === "USD" || !USD_RATES[cur]) {
    return { primary: usdStr, estimate: "" };
  }
  try {
    const converted = priceUsd * USD_RATES[cur];
    const localStr = new Intl.NumberFormat(lang, { style: "currency", currency: cur }).format(converted);
    return { primary: usdStr, estimate: `${t(lang, "estLocal")} ~${localStr}` };
  } catch {
    return { primary: usdStr, estimate: "" };
  }
}

export function localizeProductUrl(item, lang, country) {
  if (item.asin) {
    const domain = AMAZON_DOMAIN_BY_COUNTRY[country] || "amazon.com";
    return `https://www.${domain}/dp/${item.asin}`;
  }
  if (item.playPackage) {
    const hl = lang.replace("-", "_");
    return `https://play.google.com/store/apps/details?id=${item.playPackage}&hl=${encodeURIComponent(hl)}&gl=${encodeURIComponent(country)}`;
  }
  if (item.url && item.url.includes("apps.microsoft.com/detail/")) {
    const clean = item.url.split("?")[0];
    return `${clean}?hl=${encodeURIComponent(lang)}&gl=${encodeURIComponent(country)}`;
  }
  return item.url || "#";
}

export function applyDocumentLocale(lang) {
  const baseLang = lang === "zh-Hans" ? "zh-Hans" : lang === "zh-Hant" ? "zh-Hant" : lang;
  document.documentElement.lang = baseLang;
  document.documentElement.dir = RTL_LANGS.has(lang.split("-")[0]) ? "rtl" : "ltr";
}

export function initLocaleControls(onChange) {
  const state = detectDefaultRegionAndLanguage();
  applyDocumentLocale(state.lang);

  const countrySelect = document.getElementById("country-select");
  const langSelect = document.getElementById("language-select");
  const statusEl = document.getElementById("locale-status-text");

  const populateSelects = () => {
    if (langSelect) {
      langSelect.replaceChildren();
      for (const l of LANGUAGES) {
        const opt = document.createElement("option");
        opt.value = l.code;
        opt.textContent = l.name;
        if (l.code === state.lang) opt.selected = true;
        langSelect.append(opt);
      }
    }
    if (countrySelect) {
      countrySelect.replaceChildren();
      const sorted = [...COUNTRY_CODES]
        .map((code) => ({ code, name: getCountryName(code, state.lang) }))
        .sort((a, b) => a.name.localeCompare(b.name, state.lang));
      for (const c of sorted) {
        const opt = document.createElement("option");
        opt.value = c.code;
        opt.textContent = `${c.name} (${c.code})`;
        if (c.code === state.country) opt.selected = true;
        countrySelect.append(opt);
      }
    }
    if (statusEl) {
      const cName = getCountryName(state.country, state.lang);
      const lObj = LANGUAGES.find((x) => x.code === state.lang);
      const cur = getCurrencyForCountry(state.country);
      statusEl.textContent = `${t(state.lang, "regionBanner")}: ${cName} (${cur}) · ${lObj ? lObj.name : state.lang}`;
    }
  };

  const applyTranslations = () => {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(state.lang, key);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(state.lang, key));
    });
  };

  const updateUrlAndStorage = () => {
    localStorage.setItem("mot_lang", state.lang);
    localStorage.setItem("mot_country", state.country);
    const u = new URL(window.location.href);
    u.searchParams.set("lang", state.lang);
    u.searchParams.set("country", state.country);
    window.history.replaceState({}, "", u.toString());
  };

  populateSelects();
  applyTranslations();

  if (langSelect) {
    langSelect.addEventListener("change", () => {
      state.lang = langSelect.value;
      applyDocumentLocale(state.lang);
      updateUrlAndStorage();
      populateSelects();
      applyTranslations();
      if (onChange) onChange({ ...state });
    });
  }
  if (countrySelect) {
    countrySelect.addEventListener("change", () => {
      state.country = countrySelect.value;
      updateUrlAndStorage();
      populateSelects();
      if (onChange) onChange({ ...state });
    });
  }

  return state;
}

export function initResponsiveNavbar() {
  if (!Object.hasOwn(HTMLElement.prototype, "popover")) {
    import("https://unpkg.com/@oddbird/popover-polyfill@latest/dist/popover.min.js").catch(() => {});
  }
  const header = document.querySelector(".site-header");
  const inner = header?.querySelector(".header-inner");
  const menu = document.getElementById("site-menu");
  const menuBtn = header?.querySelector(".menu-button");
  if (!header || !inner || !menu || !menuBtn) return;

  let lastWidth = header.clientWidth;

  const measure = () => {
    const wasWide = header.classList.contains("is-wide");
    const wasOpen = !wasWide && menu.matches(":popover-open");
    header.classList.add("is-measuring");
    header.classList.add("is-wide");
    menu.removeAttribute("popover");
    const fits = inner.scrollWidth <= inner.clientWidth;
    if (!fits) {
      header.classList.remove("is-wide");
      menu.setAttribute("popover", "auto");
      if (wasOpen && typeof menu.showPopover === "function") {
        try { menu.showPopover(); } catch { /* ignore */ }
      }
    }
    requestAnimationFrame(() => header.classList.remove("is-measuring"));
  };

  measure();
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => {
      const w = header.clientWidth;
      if (header.classList.contains("is-wide") || w > lastWidth) {
        measure();
      }
      lastWidth = w;
    });
    ro.observe(header);
  } else {
    window.addEventListener("resize", measure);
  }
}
