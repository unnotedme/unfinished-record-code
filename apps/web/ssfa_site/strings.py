"""Interface words in both official languages (ADR-008). Law text and titles come from the records."""

SECTIONS = {
    "cite": {"en": "research/how-to-cite", "fr": "recherche/comment-citer"},
    "feed": {"en": "research/updates", "fr": "recherche/mises-a-jour"},
    "acts": {"en": "acts", "fr": "lois"},
    "regulations": {"en": "regulations", "fr": "reglements"},
    "categories": {"en": "categories", "fr": "categories"},
    "constitution": {"en": "constitution-and-courts", "fr": "constitution-et-tribunaux"},
    "timeline": {"en": "timeline", "fr": "chronologie"},
    "sources": {"en": "sources", "fr": "sources"},
    "methods": {"en": "methods", "fr": "methodes"},
    "coverage": {"en": "coverage", "fr": "couverture"},
    "jurisdictions": {"en": "jurisdictions", "fr": "competences"},
    "about": {"en": "about", "fr": "a-propos"},
    "report": {"en": "report-an-error", "fr": "signaler-une-erreur"},
    "explore": {"en": "explore", "fr": "explorer"},
    "gaps": {"en": "progress-and-gaps", "fr": "progres-et-ecarts"},
    "research": {"en": "research", "fr": "recherche"},
    "records": {"en": "all-records", "fr": "tous-les-textes"},
    "legislation": {"en": "legislation", "fr": "legislation"},
    "historical": {"en": "historical-laws", "fr": "lois-historiques"},
    "federal": {"en": "jurisdictions/federal", "fr": "competences/federal"},
    "municipal": {"en": "jurisdictions/municipal", "fr": "competences/municipal"},
    "comparison": {"en": "jurisdictions/comparison", "fr": "competences/comparaison"},
    "implementation": {"en": "progress-and-gaps/implementation", "fr": "progres-et-ecarts/mise-en-oeuvre"},
    "commitments": {"en": "progress-and-gaps/commitments", "fr": "progres-et-ecarts/engagements"},
    "change": {"en": "progress-and-gaps/historical-change", "fr": "progres-et-ecarts/changement-historique"},
    "unresolved": {"en": "progress-and-gaps/unresolved", "fr": "progres-et-ecarts/non-resolu"},
    "data": {"en": "research/data", "fr": "recherche/donnees"},
    "principles": {"en": "about/editorial-principles", "fr": "a-propos/principes-editoriaux"},
}

# The main navigation: five groups, each opening on a landing page; the pages inside a group are listed under it.
NAV_GROUPS = [("explore", "explore", ["records", "categories", "legislation", "historical", "constitution", "timeline"]),
              ("across", "jurisdictions", ["federal", "jurisdictions", "municipal", "comparison"]),
              ("gaps", "gaps", ["implementation", "commitments", "change", "unresolved"]),
              ("research", "research", ["sources", "coverage", "methods", "data", "cite", "feed"]),
              ("about", "about", ["about", "principles", "report"])]
# pages that sit inside a group without their own entry in its list: the entry they belong under
NAV_PARENT = {"acts": "legislation", "regulations": "legislation"}

T = {
    "en": {
        "site": "Canada's Unfinished Record",
        "tagline": "The evolving history of rights, equality, and justice in Canada.",
        "other_lang": "Français", "other_lang_code": "fr",
        "skip": "Skip to main content",
        "nav_label": "Main",
        "nav": {"categories": "Categories", "acts": "Acts", "regulations": "Regulations", "constitution": "Constitution and courts",
                "timeline": "History", "jurisdictions": "Jurisdictions", "sources": "Sources", "coverage": "Coverage", "methods": "Methods", "about": "About"},
        "home": "Home",
        "preview": "Private preview. Not for publication: this build contains LEGISinfo content, which needs Parliament's permission to republish.",
        "footer_official": "This is not the official version of any law. For legal purposes, use the official publications linked on each page.",
        "footer_ogl": "Contains information licensed under the Open Government Licence – Canada. The Constitution Acts as enacted are from legislation.gov.uk, under the Open Government Licence v3.0.",
        "footer_licence": "Code under Apache-2.0; the project's own text under CC BY 4.0; each law keeps its source's terms.",
        "ruler_label": "Enactments we hold, by year, from 1867 to {today}",
        "ruler_today": "today",
        "home_counts": "{acts} federal Acts and {regs} regulations in English and French, with {versions} dated versions.",
        "files_n": "{n} files",
        "start_here": "Start here",
        "start_acts": "Browse every federal Act in force",
        "start_constitution": "Read the Constitution Acts and the Charter's equality section",
        "start_aca": "See how the Accessible Canada Act has changed",
        "start_timeline": "See when the laws were made",
        "official": "Official version",
        "read_text": "Read the text",
        "sections_n": "{n} sections",
        "text_heading": "Text",
        "text_unofficial": "Unofficial reproduction, current to {date}. Read the official version at",
        "text_unofficial_nodate": "Unofficial reproduction. Read the official version at",
        "contents": "Contents",
        "facts": "Details",
        "categories_title": "Categories",
        "categories_intro": "Laws grouped by the area of equality, human rights or accessibility they concern. A law can belong to more than one category.",
        "categories_note": "Categories were suggested with the help of AI and approved by the project lead. Regulations take the categories of the Act they are made under.",
        "categories_none": "No categories have been approved yet.",
        "categories_count": "{acts} {acts_w}, {regs} {regs_w}",
        "count_words": {"act": ("Act", "Acts"), "reg": ("regulation", "regulations")},
        "categories_regs": "Regulations made under these Acts",
        "category_fact": "Categories",
        "from_act": "(from the Act it is made under)",
        "citation": "Citation", "chapter": "Chapter", "enacted": "Enacted", "current_to": "Text current to",
        "long_title": "Long title", "registered": "Registered", "number": "Number", "made_under": "Made under",
        "in_force_from": "In force from", "date_basis": "How we know the date",
        "versions_heading": "Versions",
        "versions_intro": "Each row is a distinct text of this law and the dates it applied.",
        "version": "Version", "from": "From", "until": "Until", "now": "today", "on_or_before": "on or before",
        "versions_ruler": "Versions of this text since {first}, ending today",
        "history_note": "Versions back to 2003 are still being loaded, so earlier ones may be missing here.",
        "regs_heading": "Regulations made under this Act",
        "regs_none": "No regulations made under this Act are in the collection yet.",
        "changed_heading": "Acts of Parliament that changed it",
        "changed_intro": "Annual statutes cited in this Act's own amendment notes.",
        "changed_none": "This Act's text cites no amending statute since 2001.",
        "sc": "S.C. {y}, c. {c}",
        "bills_heading": "Bills (LEGISinfo, private preview)",
        "bill": "Bill", "session": "Session", "link": "Link", "assent": "Royal Assent",
        "link_words": {"enacts": "enacted it", "amends": "amended it"},
        "sources_heading": "Evidence and provenance",
        "map_credit": "Borders: Natural Earth (public domain), simplified for this map. Small islands are not drawn.", "map_sources_h": "Map", "map_sources": "The borders on the Jurisdictions map come from Natural Earth, a public-domain dataset, projected the way Statistics Canada maps Canada and simplified for the web:", "map_label": "Map of provinces and territories",
        "map_intro": "Choose what the colours show, and select a province or territory to open its page.",
        "map_show": "Colour by",
        "map_modes": {"listed": "Laws and agencies listed", "access": "Automated reading", "terms": "Terms of use", "pilot": "Pilot"},
        "map_legend": {"listed": [["strong", "Some listed"], ["none", "None yet"]],
                       "access": [["strong", "Open"], ["mid", "Unavailable when checked"], ["warn", "Refused"]],
                       "terms": [["strong", "Read"], ["none", "Not yet read"]],
                       "pilot": [["strong", "Pilot jurisdiction"], ["none", "Not in the pilot"]]},
        "map_short": {"access": {"ok": "Open", "blocked": "Refused", "unavailable": "No reply"}, "terms": {"read": "Read", "not_read": "Not read"}, "pilot": {"yes": "Pilot", "no": "—"}},
        "map_summary": "{name}. Listed with a link: {n}. Automated reading: {access}. Terms of use: {terms}.",
        "map_pilot": "Pilot jurisdiction.",
        "map_federal": "Federal law is collected in full: {acts} Acts and {regs} regulations.",
        "j_title": "Jurisdictions",
        "j_intro": "Rights law in Canada is made by Parliament, ten provincial and three territorial legislatures, and municipal councils. Each province and territory has a page here, even where little is collected yet, so you can see what exists, where the official texts are and what is missing.",
        "j_federal_desc": "Acts, regulations, constitutional texts and court decisions, collected in full.",
        "j_col_name": "Jurisdiction", "j_col_listed": "Listed with a link", "j_col_model": "How the source is used",
        "j_models_h": "How sources are used",
        "j_models_intro": "Not every text can be copied. Each source is used in one of five ways, depending on its terms of use. A law can be listed and linked even when its text cannot be copied.",
        "j_models": {"A": "Full text held", "B": "Through an authorized interface", "C": "Details only", "D": "Link only", "E": "Archive or on request"},
        "j_models_desc": {"A": "The text, its versions and its details are stored and shown here.", "B": "The fields an official interface allows are stored, under its licence.",
                          "C": "Title, dates, identifiers and the official link are stored, from data the source provides.", "D": "Title, citation and the official link, recorded by hand. The text stays on the official site.",
                          "E": "A description of the record, where it is kept and how to request it."},
        "j_lede": "What this project holds for {name}, where the official texts are, and what is still missing.",
        "j_legis_h": "Official legislation source",
        "j_linked_h": "Laws listed with a link",
        "j_linked_intro": "Each law is listed with its title, citation and a link to the official text. The text is not copied here until the source's terms of use have been read and allow it. Titles and citations are facts, so listing them needs no permission.",
        "j_col_law": "Law", "j_col_citation": "Citation", "j_col_current": "Text current to (as the source states)", "j_col_checked": "Link checked",
        "j_agencies_h": "Human rights commission and tribunal",
        "j_agencies_intro": "Their decisions interpret the law but are not law themselves, so they will be kept as a separate kind of record.",
        "j_kinds": {"act": "Act", "regulation": "Regulation", "bylaw": "By-law", "policy": "Policy", "commission": "Commission", "tribunal": "Tribunal"},
        "j_cities_h": "City by-laws (pilot)",
        "j_gaps_h": "Not yet in the collection",
        "j_gaps": ["The text of these laws and their earlier versions", "Regulations", "Other laws touching rights and equality, such as education, employment and housing", "Repealed laws", "Commission and tribunal decisions", "Municipal by-laws and policies"],
        "j_not_started": "Only the official legislation source is registered so far. Laws, agencies and cities in {name} have not been researched yet.",
        "j_see_coverage": "All sources and their checks are listed in",
        "j_none": "None yet",
        "cov_title": "Research coverage",
        "cov_intro": "What this collection holds, and what it does not yet. Canadian rights law is spread across federal, provincial, territorial and municipal governments, and across laws, regulations, by-laws, policies and decisions. So far only federal law has been collected.",
        "cov_summary": "{collected} of {total} jurisdictions collected. {registered} provincial and territorial legislation sources registered, {readable} of them open to automated reading when checked; terms of use read for {terms} of them. {cities} pilot cities registered.",
        "cov_juris_h": "Provinces and territories", "cov_cities_h": "Cities (pilot)", "cov_kinds_h": "Kinds of record",
        "cov_juris_intro": "The official legislation source for each jurisdiction. Nothing is collected from a source until its terms of use have been read and allow it.",
        "cov_cities_intro": "Three cities test how municipal by-laws are published: Halifax, Toronto and Vancouver. A city's policy or accessibility plan is not a by-law, and will be recorded as a separate kind of record.",
        "cov_kinds_intro": "Laws, decisions about laws and local rules are kept as separate kinds of record, even when they concern the same right.",
        "col_jurisdiction": "Jurisdiction", "col_source": "Official source", "col_access": "Automated reading", "col_terms": "Terms of use", "col_collected": "Collected",
        "col_city": "City", "col_kind": "Kind of record", "col_federal": "Federal", "col_prov": "Provinces and territories", "col_muni": "Cities",
        "cov_access": {"ok": "Open", "blocked": "Refused", "unavailable": "Unavailable"},
        "cov_terms": {"read": "Read", "not_read": "Not yet read"},
        "cov_collected": {"yes": "Yes", "partial": "Partly", "no": "Not yet"},
        "cov_checked": "Addresses checked {date}. \"Refused\" means the site turned away automated reading; this project does not get around that, so those sources will be read by a person or by agreement. \"Unavailable\" means the site did not answer at the time.",
        "cov_federal_src": "Justice Laws Website", "cov_federal_row": "Canada (federal)", "cov_federal_val": "{acts} Acts, {regs} regulations, {versions} dated versions",
        "cov_pilot": "pilot",
        "cov_kinds": [
            ["Acts (current)", "yes", "no", "—"], ["Regulations", "yes", "no", "—"], ["Earlier versions of Acts", "partial", "no", "—"],
            ["Repealed Acts", "no", "no", "—"], ["Bills", "partial", "no", "—"], ["Constitutional texts", "yes", "—", "—"],
            ["Court decisions", "partial", "no", "—"], ["Human rights commission and tribunal decisions", "no", "no", "—"],
            ["By-laws", "—", "—", "no"], ["Municipal policies and plans", "—", "—", "no"]],
        "cov_kinds_note": "Bills are held but not published, because their source's terms need Parliament's permission. Court decisions are a small hand-picked set. Earlier versions of Acts are partly collected; more are being added.",
        "cov_methods": "How records are collected and checked is explained in",
        "glance": "At a glance", "jurisdiction": "Jurisdiction", "jurisdictions": {"CA": "Federal", "NS": "Nova Scotia", "INTL": "International"},
        "current_version": "Current version", "current_version_val": "Version {n} of {total}, from {date}",
        "length": "Length", "regs_count": "Regulations made under it",
        "purpose_heading": "Purpose", "purpose_intro": "In the law's own words:",
        "parts_heading": "Main parts",
        "profile_heading": "Research profile",
        "profile_intro": "What the law sets out, summarized from its text. Each point links to the sections it comes from; the official text has the exact wording. Reports, court decisions and other evidence about how the law has worked are not in the collection yet.",
        "cite_word": "s.",
        "prov_file": "Stored copy of the current text:", "prov_versions": "{n} dated versions held",
        "prov_profile": "Research profile written {date}, from version {n}",
        "retrieved": "retrieved {date}",
        "fallback": "Available in English only.",
        "acts_title": "Federal Acts", "acts_intro": "Every consolidated federal Act Justice Canada publishes, in its current form.",
        "regs_title": "Federal regulations", "regs_intro": "Regulations are made under an Act and often hold its details: who must report, who qualifies, what is paid.",
        "constitution_title": "Constitution and courts",
        "constitution_intro": "The Constitution Acts as the UK Parliament enacted them, the Charter's equality section, and court decisions we cite.",
        "filter": "Filter by title or number", "filter_acts": "Filter by title, chapter or category", "filter_count": "{n} shown",
        "col_title": "Title", "col_chapter": "Chapter", "col_enacted": "Enacted", "col_versions": "Versions",
        "col_number": "Number", "col_act": "Made under", "col_type": "Kind", "col_date": "Date",
        "types": {"act": "Act", "regulation": "Regulation", "constitutional_provision": "Constitution",
                  "constitutional_amendment": "Constitutional amendment", "court_decision": "Court decision",
                  "international_convention": "International convention"},
        "timeline_title": "History of rights",
        "history_intro": "Acts, constitutional texts and court decisions on equality, human rights and accessibility, in the order they happened. Choose a decade, a category or a kind of record to narrow the list.",
        "history_scope": "Everything here is federal. Repealed Acts, bills and provincial law are not in the collection yet, so this is not yet a complete history. More in",
        "history_nocat": "Constitutional texts and court decisions have no categories yet, so they appear only when all categories are shown.",
        "history_missing": "{n} Acts with a category give no year in their files and are not listed.",
        "f_label": "Filter the history", "f_decade": "Decade", "f_category": "Category", "f_kind": "Kind of record",
        "f_all_decades": "All decades", "f_all_categories": "All categories", "f_all_kinds": "All kinds", "f_reset": "Show everything",
        "f_kinds": {"act": "Acts passed", "amended": "Changes to Acts", "constitution": "Constitution", "decision": "Court decisions", "convention": "International agreements"},
        "ev_kinds": {"act": "Act passed", "amended": "Act changed", "constitution": "Constitution", "decision": "Court decision", "convention": "International agreement"},
        "ev_new_version": "Version {n} in force from this date.", "ev_see_changes": "See what changed",
        "history_empty": "Nothing matches these choices. Change a filter, or choose Show everything.", "f_search": "Search titles", "f_compact": "Compact view",
        "strip_label": "Entries by decade", "strip_bar": "{dec}: {n} entries", "strip_bar_one": "{dec}: 1 entry",
        "strip_hint": "Bars show entries per decade, coloured by category. Choose a decade to show only its entries; choose it again to show all.",
        "history_count": "{n} entries shown", "history_count_one": "{n} entry shown",
        "figures_title": "In figures", "figures_caption": "Acts by decade of enactment",
        "img_source": "Source:", "img_via": "via", "public_domain": "public domain",
        "images_title": "Images", "images_intro": "The images come from Wikimedia Commons. Each is in the public domain or under the licence shown, keeps that licence, and was resized for this site.",
        "col_image": "Image", "col_law": "Law", "col_author": "Author",
        "timeline_intro": "Federal Acts in force today, by the decade in which each was enacted. Acts that have been repealed are not in this collection yet, so earlier decades look emptier than they were.",
        "timeline_missing": "{n} Acts give no year in their files, for example the Access to Information Act, and are not counted.",
        "see_figures": "Explore the history of rights",
        "decade": "Decade", "acts_count": "Acts",
        "cat_timeline_title": "Categories by decade",
        "cat_timeline_intro": "Acts in each category, by the decade in which they were enacted. The bigger the dot, the more Acts; the number is under each dot. An Act in more than one category is counted in each.",
        "category": "Category",
        "chart_table": "The same figures as a table",
        "sources_title": "Sources and their terms",
        "sources_intro": "Every record names its source. These are the sources this site republishes from, and what their terms allow.",
        "not_shown": "Not shown on this site: Parliament's LEGISinfo bill records, until Parliament grants permission to republish them.",
        "licence": "Terms", "institution": "Publisher",
        "about_title": "About this site",
        "methods_title": "Methods and limitations",
        "about_methods": "How the collection was built, and what it does not cover yet:",
        "col_changes": "Changes", "compare_link": "Compare with version {n}",
        "changes_title": "{title}: changes in version {n}",
        "changes_intro": "What changed in the wording of the sections between version {old} ({old_from}) and version {new} ({new_from}). Removed words are struck through and added words are underlined. Amendment notes, headings and layout are not compared.",
        "changes_summary": "Sections changed: {changed}. Added: {added}. Removed: {removed}.",
        "changes_none": "No change to the wording of any section was found. These versions differ only in material that is not compared, such as amendment notes, headings, coming-into-force details or layout.",
        "kind": {"changed": "Changed", "added": "Added", "removed": "Removed"},
        "sr_removed": "removed:", "sr_added": "added:", "section_word": "Section",
        "prev_change": "Previous: version {n}", "next_change": "Next: version {n}",
        "all_versions": "All versions of this Act",
        "methods_errors": '<h2>Errors</h2>\n<p>If something is wrong or missing, please <a href="{report}">report an error</a>.</p>\n',
        "notes": "Record notes",
        "cited_source": "Read the decision at",
        "not_found": "Page not found", "not_found_body": "There is no page at this address. Start from the home page.",
        "lang_name": {"en": "English", "fr": "French"},
        "report_title": "Report an error",
        "report_this": "Report an error on this page",
        "report_link": "Report an error",
    },
    "fr": {
        "site": "Canada's Unfinished Record",
        "tagline": "L'histoire en évolution des droits, de l'égalité et de la justice au Canada.",
        "other_lang": "English", "other_lang_code": "en",
        "skip": "Passer au contenu principal",
        "nav_label": "Principal",
        "nav": {"categories": "Catégories", "acts": "Lois", "regulations": "Règlements", "constitution": "Constitution et tribunaux",
                "timeline": "Histoire", "jurisdictions": "Compétences", "sources": "Sources", "coverage": "Couverture", "methods": "Méthodes", "about": "À propos"},
        "home": "Accueil",
        "preview": "Aperçu privé. Ne pas publier : cette version contient des données de LEGISinfo, dont la reproduction exige la permission du Parlement.",
        "footer_official": "Ceci n'est la version officielle d'aucune loi. À des fins juridiques, consultez les publications officielles indiquées sur chaque page.",
        "footer_ogl": "Contient des informations visées par la Licence du gouvernement ouvert – Canada. Les lois constitutionnelles dans leur version édictée proviennent de legislation.gov.uk, sous la Open Government Licence v3.0.",
        "footer_licence": "Code sous licence Apache-2.0; textes du projet sous CC BY 4.0; chaque loi conserve les conditions de sa source.",
        "ruler_label": "Textes édictés que nous conservons, par année, de 1867 à {today}",
        "ruler_today": "aujourd'hui",
        "home_counts": "{acts} lois fédérales et {regs} règlements en français et en anglais, avec {versions} versions datées.",
        "files_n": "{n} fichiers",
        "start_here": "Pour commencer",
        "start_acts": "Parcourir toutes les lois fédérales en vigueur",
        "start_constitution": "Lire les lois constitutionnelles et l'article de la Charte sur l'égalité",
        "start_aca": "Voir l'évolution de la Loi canadienne sur l'accessibilité",
        "start_timeline": "Voir quand les lois ont été adoptées",
        "official": "Version officielle",
        "read_text": "Lire le texte",
        "sections_n": "{n} articles",
        "text_heading": "Texte",
        "text_unofficial": "Reproduction non officielle, à jour au {date}. Lisez la version officielle sur",
        "text_unofficial_nodate": "Reproduction non officielle. Lisez la version officielle sur",
        "contents": "Table des matières",
        "facts": "Détails",
        "categories_title": "Catégories",
        "categories_intro": "Les lois regroupées selon le domaine de l'égalité, des droits de la personne ou de l'accessibilité qu'elles touchent. Une loi peut appartenir à plus d'une catégorie.",
        "categories_note": "Les catégories ont été proposées avec l'aide de l'IA et approuvées par la personne responsable du projet. Les règlements prennent les catégories de la loi en vertu de laquelle ils sont pris.",
        "categories_none": "Aucune catégorie n'a encore été approuvée.",
        "categories_count": "{acts} {acts_w}, {regs} {regs_w}",
        "count_words": {"act": ("loi", "lois"), "reg": ("règlement", "règlements")},
        "categories_regs": "Règlements pris en vertu de ces lois",
        "category_fact": "Catégories",
        "from_act": "(selon la loi en vertu de laquelle il est pris)",
        "citation": "Référence", "chapter": "Chapitre", "enacted": "Édictée", "current_to": "Texte à jour au",
        "long_title": "Titre intégral", "registered": "Enregistré", "number": "Numéro", "made_under": "Pris en vertu de",
        "in_force_from": "En vigueur depuis", "date_basis": "Source de la date",
        "versions_heading": "Versions",
        "versions_intro": "Chaque ligne est un texte distinct de cette loi et la période où il s'appliquait.",
        "version": "Version", "from": "Du", "until": "Au", "now": "aujourd'hui", "on_or_before": "au plus tard le",
        "versions_ruler": "Versions de ce texte depuis {first}, jusqu'à aujourd'hui",
        "history_note": "Les versions remontant à 2003 sont en cours de chargement; des versions plus anciennes peuvent manquer ici.",
        "regs_heading": "Règlements pris en vertu de cette loi",
        "regs_none": "Aucun règlement pris en vertu de cette loi ne figure encore dans la collection.",
        "changed_heading": "Lois du Parlement qui l'ont modifiée",
        "changed_intro": "Lois annuelles citées dans les notes de modification de cette loi.",
        "changed_none": "Le texte de cette loi ne cite aucune loi modificative depuis 2001.",
        "sc": "L.C. {y}, ch. {c}",
        "bills_heading": "Projets de loi (LEGISinfo, aperçu privé)",
        "bill": "Projet de loi", "session": "Session", "link": "Lien", "assent": "Sanction royale",
        "link_words": {"enacts": "l'a édictée", "amends": "l'a modifiée"},
        "sources_heading": "Preuves et provenance",
        "map_credit": "Frontières : Natural Earth (domaine public), simplifiées pour cette carte. Les petites îles ne sont pas dessinées.", "map_sources_h": "Carte", "map_sources": "Les frontières de la carte des compétences proviennent de Natural Earth, un jeu de données du domaine public, projetées comme Statistique Canada représente le Canada et simplifiées pour le Web :", "map_label": "Carte des provinces et territoires",
        "map_intro": "Choisissez ce que montrent les couleurs, et sélectionnez une province ou un territoire pour ouvrir sa page.",
        "map_show": "Couleur selon",
        "map_modes": {"listed": "Lois et organismes inscrits", "access": "Lecture automatisée", "terms": "Conditions d'utilisation", "pilot": "Projet pilote"},
        "map_legend": {"listed": [["strong", "Certains inscrits"], ["none", "Aucun pour l'instant"]],
                       "access": [["strong", "Ouverte"], ["mid", "Indisponible lors de la vérification"], ["warn", "Refusée"]],
                       "terms": [["strong", "Lues"], ["none", "Pas encore lues"]],
                       "pilot": [["strong", "Compétence pilote"], ["none", "Hors du projet pilote"]]},
        "map_short": {"access": {"ok": "Ouverte", "blocked": "Refusée", "unavailable": "Sans rép."}, "terms": {"read": "Lues", "not_read": "Non lues"}, "pilot": {"yes": "Pilote", "no": "—"}},
        "map_summary": "{name}. Inscrits avec un lien : {n}. Lecture automatisée : {access}. Conditions d'utilisation : {terms}.",
        "map_pilot": "Compétence pilote.",
        "map_federal": "Le droit fédéral est recueilli en entier : {acts} lois et {regs} règlements.",
        "j_title": "Compétences",
        "j_intro": "Au Canada, le droit des droits de la personne est fait par le Parlement, dix assemblées législatives provinciales et trois territoriales, et les conseils municipaux. Chaque province et territoire a sa page ici, même lorsque peu de documents sont recueillis, afin de montrer ce qui existe, où se trouvent les textes officiels et ce qui manque.",
        "j_federal_desc": "Lois, règlements, textes constitutionnels et décisions judiciaires, recueillis en entier.",
        "j_col_name": "Compétence", "j_col_listed": "Inscrits avec un lien", "j_col_model": "Utilisation de la source",
        "j_models_h": "Comment les sources sont utilisées",
        "j_models_intro": "Tous les textes ne peuvent pas être copiés. Chaque source est utilisée de l'une de cinq façons, selon ses conditions d'utilisation. Une loi peut être inscrite avec un lien même si son texte ne peut pas être copié.",
        "j_models": {"A": "Texte intégral conservé", "B": "Par une interface autorisée", "C": "Renseignements seulement", "D": "Lien seulement", "E": "Archives ou sur demande"},
        "j_models_desc": {"A": "Le texte, ses versions et ses renseignements sont conservés et affichés ici.", "B": "Les champs que permet une interface officielle sont conservés, selon sa licence.",
                          "C": "Le titre, les dates, les identifiants et le lien officiel sont conservés, à partir des données fournies par la source.", "D": "Le titre, la référence et le lien officiel, consignés à la main. Le texte reste sur le site officiel.",
                          "E": "Une description du document, l'endroit où il est conservé et la façon de le demander."},
        "j_lede": "{name} : ce que le projet contient, où se trouvent les textes officiels, et ce qui manque encore.",
        "j_legis_h": "Source officielle des lois",
        "j_linked_h": "Lois inscrites avec un lien",
        "j_linked_intro": "Chaque loi est inscrite avec son titre, sa référence et un lien vers le texte officiel. Le texte n'est pas copié ici avant que les conditions d'utilisation de la source aient été lues et le permettent. Les titres et les références sont des faits; leur inscription ne demande aucune permission.",
        "j_col_law": "Loi", "j_col_citation": "Référence", "j_col_current": "Texte à jour au (selon la source)", "j_col_checked": "Lien vérifié",
        "j_agencies_h": "Commission et tribunal des droits de la personne",
        "j_agencies_intro": "Leurs décisions interprètent la loi sans être des lois; elles seront conservées comme un type de document distinct.",
        "j_kinds": {"act": "Loi", "regulation": "Règlement", "bylaw": "Règlement municipal", "policy": "Politique", "commission": "Commission", "tribunal": "Tribunal"},
        "j_cities_h": "Règlements municipaux (projet pilote)",
        "j_gaps_h": "Pas encore dans la collection",
        "j_gaps": ["Le texte de ces lois et leurs versions antérieures", "Les règlements", "Les autres lois touchant les droits et l'égalité, comme l'éducation, l'emploi et le logement", "Les lois abrogées", "Les décisions des commissions et des tribunaux", "Les règlements et politiques municipaux"],
        "j_not_started": "Seule la source officielle des lois est inscrite pour l'instant. Les lois, organismes et villes de cette compétence n'ont pas encore été étudiés.",
        "j_see_coverage": "Toutes les sources et leurs vérifications figurent dans",
        "j_none": "Aucune pour l'instant",
        "cov_title": "Couverture de la recherche",
        "cov_intro": "Ce que contient cette collection, et ce qu'elle ne contient pas encore. Le droit canadien des droits de la personne est réparti entre les gouvernements fédéral, provinciaux, territoriaux et municipaux, et entre lois, règlements, règlements municipaux, politiques et décisions. Pour l'instant, seul le droit fédéral a été recueilli.",
        "cov_summary": "Compétences recueillies : {collected} sur {total}. {registered} sources de lois provinciales et territoriales inscrites, dont {readable} ouvertes à la lecture automatisée lors de la vérification; conditions d'utilisation lues pour {terms} d'entre elles. {cities} villes pilotes inscrites.",
        "cov_juris_h": "Provinces et territoires", "cov_cities_h": "Villes (projet pilote)", "cov_kinds_h": "Types de documents",
        "cov_juris_intro": "La source officielle des lois de chaque compétence. Rien n'est recueilli d'une source avant que ses conditions d'utilisation aient été lues et le permettent.",
        "cov_cities_intro": "Trois villes servent à vérifier comment les règlements municipaux sont publiés : Halifax, Toronto et Vancouver. La politique ou le plan d'accessibilité d'une ville n'est pas un règlement municipal; il sera consigné comme un type de document distinct.",
        "cov_kinds_intro": "Les lois, les décisions qui les interprètent et les règles locales sont des types de documents distincts, même lorsqu'ils portent sur le même droit.",
        "col_jurisdiction": "Compétence", "col_source": "Source officielle", "col_access": "Lecture automatisée", "col_terms": "Conditions d'utilisation", "col_collected": "Recueilli",
        "col_city": "Ville", "col_kind": "Type de document", "col_federal": "Fédéral", "col_prov": "Provinces et territoires", "col_muni": "Villes",
        "cov_access": {"ok": "Ouverte", "blocked": "Refusée", "unavailable": "Indisponible"},
        "cov_terms": {"read": "Lues", "not_read": "Pas encore lues"},
        "cov_collected": {"yes": "Oui", "partial": "En partie", "no": "Pas encore"},
        "cov_checked": "Adresses vérifiées le {date}. « Refusée » signifie que le site a refusé la lecture automatisée; le projet ne contourne pas ce refus, et ces sources seront donc consultées par une personne ou par entente. « Indisponible » signifie que le site n'a pas répondu à ce moment.",
        "cov_federal_src": "Site Web de la législation (Justice)", "cov_federal_row": "Canada (fédéral)", "cov_federal_val": "{acts} lois, {regs} règlements, {versions} versions datées",
        "cov_pilot": "pilote",
        "cov_kinds": [
            ["Lois (en vigueur)", "yes", "no", "—"], ["Règlements", "yes", "no", "—"], ["Versions antérieures des lois", "partial", "no", "—"],
            ["Lois abrogées", "no", "no", "—"], ["Projets de loi", "partial", "no", "—"], ["Textes constitutionnels", "yes", "—", "—"],
            ["Décisions judiciaires", "partial", "no", "—"], ["Décisions des commissions et tribunaux des droits de la personne", "no", "no", "—"],
            ["Règlements municipaux", "—", "—", "no"], ["Politiques et plans municipaux", "—", "—", "no"]],
        "cov_kinds_note": "Les projets de loi sont conservés mais non publiés, car les conditions de leur source exigent la permission du Parlement. Les décisions judiciaires forment un petit ensemble choisi à la main. Les versions antérieures des lois sont recueillies en partie; d'autres s'ajoutent.",
        "cov_methods": "La façon dont les documents sont recueillis et vérifiés est expliquée dans",
        "glance": "En bref", "jurisdiction": "Compétence", "jurisdictions": {"CA": "Fédérale", "NS": "Nouvelle-Écosse", "INTL": "Internationale"},
        "current_version": "Version actuelle", "current_version_val": "Version {n} sur {total}, depuis le {date}",
        "length": "Longueur", "regs_count": "Règlements pris en vertu de la loi",
        "purpose_heading": "Objet", "purpose_intro": "Selon le texte même de la loi :",
        "parts_heading": "Principales parties",
        "profile_heading": "Profil de recherche",
        "profile_intro": "Ce que prévoit la loi, résumé à partir de son texte. Chaque point renvoie aux articles dont il provient; le texte officiel en donne le libellé exact. Les rapports, décisions judiciaires et autres preuves sur l'application de la loi ne sont pas encore dans la collection.",
        "cite_word": "art.",
        "prov_file": "Copie conservée du texte actuel :", "prov_versions": "{n} versions datées conservées",
        "prov_profile": "Profil de recherche rédigé le {date}, à partir de la version {n}",
        "retrieved": "consulté le {date}",
        "fallback": "Disponible en anglais seulement.",
        "acts_title": "Lois fédérales", "acts_intro": "Toutes les lois fédérales codifiées publiées par Justice Canada, dans leur forme actuelle.",
        "regs_title": "Règlements fédéraux", "regs_intro": "Les règlements sont pris en vertu d'une loi et en précisent souvent les détails : qui doit rendre compte, qui est admissible, ce qui est versé.",
        "constitution_title": "Constitution et tribunaux",
        "constitution_intro": "Les lois constitutionnelles telles qu'édictées par le Parlement du Royaume-Uni, l'article de la Charte sur l'égalité et les décisions judiciaires citées.",
        "filter": "Filtrer par titre ou numéro", "filter_acts": "Filtrer par titre, chapitre ou catégorie", "filter_count": "{n} affichés",
        "col_title": "Titre", "col_chapter": "Chapitre", "col_enacted": "Édictée", "col_versions": "Versions",
        "col_number": "Numéro", "col_act": "Pris en vertu de", "col_type": "Type", "col_date": "Date",
        "types": {"act": "Loi", "regulation": "Règlement", "constitutional_provision": "Constitution",
                  "constitutional_amendment": "Modification constitutionnelle", "court_decision": "Décision judiciaire",
                  "international_convention": "Convention internationale"},
        "timeline_title": "Histoire des droits",
        "history_intro": "Les lois, les textes constitutionnels et les décisions judiciaires sur l'égalité, les droits de la personne et l'accessibilité, dans l'ordre où ils sont survenus. Choisissez une décennie, une catégorie ou un type de document pour réduire la liste.",
        "history_scope": "Tout ce qui figure ici est fédéral. Les lois abrogées, les projets de loi et le droit provincial ne sont pas encore dans la collection : ce n'est donc pas encore une histoire complète. Pour en savoir plus :",
        "history_nocat": "Les textes constitutionnels et les décisions judiciaires n'ont pas encore de catégorie : ils n'apparaissent que lorsque toutes les catégories sont affichées.",
        "history_missing": "{n} lois classées dans une catégorie n'indiquent aucune année dans leurs fichiers et ne sont pas listées.",
        "f_label": "Filtrer l'histoire", "f_decade": "Décennie", "f_category": "Catégorie", "f_kind": "Type de document",
        "f_all_decades": "Toutes les décennies", "f_all_categories": "Toutes les catégories", "f_all_kinds": "Tous les types", "f_reset": "Tout afficher",
        "f_kinds": {"act": "Lois adoptées", "amended": "Modifications de lois", "constitution": "Constitution", "decision": "Décisions judiciaires", "convention": "Accords internationaux"},
        "ev_kinds": {"act": "Loi adoptée", "amended": "Loi modifiée", "constitution": "Constitution", "decision": "Décision judiciaire", "convention": "Accord international"},
        "ev_new_version": "Version {n} en vigueur à partir de cette date.", "ev_see_changes": "Voir ce qui a changé",
        "history_empty": "Aucune entrée ne correspond à ces choix. Modifiez un filtre ou choisissez Tout afficher.", "f_search": "Rechercher dans les titres", "f_compact": "Vue compacte",
        "strip_label": "Entrées par décennie", "strip_bar": "Années {dec} : {n} entrées", "strip_bar_one": "Années {dec} : 1 entrée",
        "strip_hint": "Les barres indiquent le nombre d'entrées par décennie, en couleur selon la catégorie. Choisissez une décennie pour n'afficher que ses entrées; choisissez-la de nouveau pour tout afficher.",
        "history_count": "{n} entrées affichées", "history_count_one": "{n} entrée affichée",
        "figures_title": "En chiffres", "figures_caption": "Lois selon la décennie d'adoption",
        "img_source": "Source :", "img_via": "via", "public_domain": "domaine public",
        "images_title": "Images", "images_intro": "Les images proviennent de Wikimedia Commons. Chacune est du domaine public ou sous la licence indiquée, qu'elle conserve, et a été redimensionnée pour ce site.",
        "col_image": "Image", "col_law": "Texte", "col_author": "Auteur",
        "timeline_intro": "Les lois fédérales en vigueur aujourd'hui, selon la décennie de leur adoption. Les lois abrogées ne figurent pas encore dans la collection : les décennies anciennes paraissent donc moins remplies qu'elles ne l'étaient.",
        "timeline_missing": "{n} lois n'indiquent aucune année dans leurs fichiers, par exemple la Loi sur l'accès à l'information, et ne sont pas comptées.",
        "see_figures": "Explorer l'histoire des droits",
        "decade": "Décennie", "acts_count": "Lois",
        "cat_timeline_title": "Les catégories par décennie",
        "cat_timeline_intro": "Les lois de chaque catégorie, selon la décennie de leur adoption. Plus le point est gros, plus il y a de lois; le nombre figure sous chaque point. Une loi qui appartient à plusieurs catégories est comptée dans chacune.",
        "category": "Catégorie",
        "chart_table": "Les mêmes données sous forme de tableau",
        "sources_title": "Sources et conditions",
        "sources_intro": "Chaque document indique sa source. Voici les sources reproduites sur ce site et ce que leurs conditions permettent.",
        "not_shown": "Absent de ce site : les fiches de projets de loi LEGISinfo du Parlement, tant que le Parlement n'en a pas permis la reproduction.",
        "licence": "Conditions", "institution": "Éditeur",
        "about_title": "À propos de ce site",
        "methods_title": "Méthodes et limites",
        "about_methods": "Comment la collection a été constituée, et ce qu'elle ne couvre pas encore :",
        "col_changes": "Modifications", "compare_link": "Comparer avec la version {n}",
        "changes_title": "{title} : modifications de la version {n}",
        "changes_intro": "Ce qui a changé dans le libellé des articles entre la version {old} ({old_from}) et la version {new} ({new_from}). Les mots supprimés sont barrés et les mots ajoutés sont soulignés. Les notes de modification, les intertitres et la mise en page ne sont pas comparés.",
        "changes_summary": "Articles modifiés : {changed}. Ajoutés : {added}. Supprimés : {removed}.",
        "changes_none": "Aucune modification du libellé des articles n'a été trouvée. Ces versions ne diffèrent que par des éléments non comparés, comme les notes de modification, les intertitres, les dispositions d'entrée en vigueur ou la mise en page.",
        "kind": {"changed": "Modifié", "added": "Ajouté", "removed": "Supprimé"},
        "sr_removed": "supprimé :", "sr_added": "ajouté :", "section_word": "Article",
        "prev_change": "Précédente : version {n}", "next_change": "Suivante : version {n}",
        "all_versions": "Toutes les versions de cette loi",
        "methods_errors": '<h2>Erreurs</h2>\n<p>Si quelque chose est inexact ou manquant, <a href="{report}">signalez une erreur</a>.</p>\n',
        "notes": "Notes sur le document",
        "cited_source": "Lire la décision sur",
        "not_found": "Page introuvable", "not_found_body": "Aucune page ne se trouve à cette adresse. Repartez de la page d'accueil.",
        "lang_name": {"en": "anglais", "fr": "français"},
        "report_title": "Signaler une erreur",
        "report_this": "Signaler une erreur sur cette page",
        "report_link": "Signaler une erreur",
    },
}

ABOUT = {
    "en": """
<p>Canada's Unfinished Record gathers Canadian laws on human rights, equality, diversity, inclusion and accessibility from 1867 to today, with every version of each text and where it came from. It is an open research project.</p>
<h2>Not the official version</h2>
<p>The texts here are unofficial reproductions. Federal laws are reproduced under the Reproduction of Federal Law Order, which asks that they be accurate and not presented as official. For any legal purpose, use the official version linked on each page.</p>
<h2>Licences</h2>
<ul>
<li>Code: Apache-2.0.</li>
<li>The project's own writing: CC BY 4.0.</li>
<li>Data: no single licence. Each record keeps its source's terms, listed on the <a href="{sources}">sources page</a>.</li>
</ul>
<h2>Indigenous data</h2>
<p>Records concerning Indigenous peoples are handled under the CARE Principles for Indigenous Data Governance. Some may be set aside until they can be reviewed with the communities concerned.</p>
<h2>Privacy</h2>
<p>This site sets no cookies and has no analytics or tracking. The service that hosts it may log visitors' IP addresses for security.</p>
<h2>Accessibility</h2>
<p>This site aims to meet WCAG 2.2 level AA. It works without JavaScript, every chart has a table with the same figures, and the text follows your browser's size and colour settings.</p>
""",
    "fr": """
<p>Canada's Unfinished Record rassemble les lois canadiennes sur les droits de la personne, l'égalité, la diversité, l'inclusion et l'accessibilité, de 1867 à aujourd'hui, avec chaque version de chaque texte et sa provenance. C'est un projet de recherche ouvert.</p>
<h2>Pas la version officielle</h2>
<p>Les textes présentés ici sont des reproductions non officielles. Les lois fédérales sont reproduites en vertu du Décret sur la reproduction de la législation fédérale, qui exige leur exactitude et interdit de les présenter comme officielles. À toute fin juridique, consultez la version officielle indiquée sur chaque page.</p>
<h2>Licences</h2>
<ul>
<li>Code : Apache-2.0.</li>
<li>Textes du projet : CC BY 4.0.</li>
<li>Données : aucune licence unique. Chaque document conserve les conditions de sa source, énumérées sur la <a href="{sources}">page des sources</a>.</li>
</ul>
<h2>Données autochtones</h2>
<p>Les documents concernant les peuples autochtones sont traités selon les principes CARE pour la gouvernance des données autochtones. Certains peuvent être mis de côté jusqu'à ce qu'ils puissent être examinés avec les communautés concernées.</p>
<h2>Confidentialité</h2>
<p>Ce site n'utilise aucun témoin (cookie) ni outil d'analyse ou de suivi. Le service qui l'héberge peut consigner l'adresse IP des visiteurs à des fins de sécurité.</p>
<h2>Accessibilité</h2>
<p>Ce site vise la conformité aux WCAG 2.2, niveau AA. Il fonctionne sans JavaScript, chaque graphique est accompagné d'un tableau des mêmes données, et le texte suit les réglages de taille et de couleur de votre navigateur.</p>
""",
}


REPORT = {
    "en": """
<p class="lede">If something on this site is wrong, tell us: a title, a date, a missing version or law, text that does not match the official version, or a page that is hard to use.</p>
<h2>How to report</h2>
<ul>
<li>On the page of any law, use <strong>Report an error on this page</strong>. It opens the form with that page already filled in.</li>
<li>Or open the form from here: <a class="read-link" href="{form}">Open the error report form</a></li>
</ul>
<p>Tell us what is wrong, what it should be, and, if you can, a link to an official source where we can check.</p>
<h2>Before you send it</h2>
<ul>
<li>The form is on GitHub. You need a free GitHub account to send it.</li>
<li>Reports are public. Do not include personal information.</li>
</ul>
<h2>What happens next</h2>
<p>A person reads every report and checks it against the source. When a record is corrected, the change is recorded, and the page changes at the next update of the site.</p>
<h2>Rights holders and accessibility</h2>
<p>Use the same form to ask for material to be removed, or to tell us about a barrier on the site.</p>
""",
    "fr": """
<p class="lede">Si quelque chose est erroné sur ce site, dites-le-nous : un titre, une date, une version ou une loi manquante, un texte qui ne correspond pas à la version officielle, ou une page difficile à utiliser.</p>
<h2>Comment signaler une erreur</h2>
<ul>
<li>Sur la page d'une loi, utilisez <strong>Signaler une erreur sur cette page</strong>. Le formulaire s'ouvre avec cette page déjà indiquée.</li>
<li>Ou ouvrez le formulaire d'ici : <a class="read-link" href="{form}">Ouvrir le formulaire de signalement</a></li>
</ul>
<p>Indiquez ce qui est erroné, ce que ce devrait être et, si possible, un lien vers une source officielle où nous pouvons vérifier.</p>
<h2>Avant d'envoyer</h2>
<ul>
<li>Le formulaire se trouve sur GitHub. Il faut un compte GitHub gratuit pour l'envoyer.</li>
<li>Les signalements sont publics. N'y mettez aucun renseignement personnel.</li>
</ul>
<h2>La suite</h2>
<p>Une personne lit chaque signalement et le compare à la source. Quand un document est corrigé, la modification est consignée et la page change à la mise à jour suivante du site.</p>
<h2>Titulaires de droits et accessibilité</h2>
<p>Utilisez le même formulaire pour demander le retrait d'un contenu ou nous signaler un obstacle sur le site.</p>
""",
}

# Methods and limitations. Fields: built, acts, regs, versions, missing, in_scope, categories, timeline, sources, errors.
METHODS = {
    "en": """
<p>This page explains what the collection contains, how its dates and categories were decided, and where it falls short. It describes the collection as built on {built}.</p>
<h2>What is in the collection</h2>
<p>Every federal Act and regulation that Justice Canada publishes in consolidated form on the Justice Laws Website, in English and French: {acts} Acts and {regs} regulations. All of them are included, not only those about equality or human rights; the <a href="{categories}">categories</a> show which ones concern those subjects.</p>
<p>The Constitution Acts, 1867 and 1982, and section 15 of the Charter as enacted come from legislation.gov.uk, and a few court decisions are entered by hand with their citations. Each record names its <a href="{sources}">source</a>.</p>
<h2>What is not in it yet</h2>
<ul>
<li>Repealed and expired Acts. Justice Canada's consolidation covers laws in force, so laws that no longer exist are missing. The collection cannot yet show how a right was restricted or taken away, and it is not yet a complete history from 1867.</li>
<li>Bills. Bills put before Parliament, including those that never passed, are recorded privately, but LEGISinfo's terms do not allow them to be republished here without permission.</li>
<li>Provincial, territorial and municipal law.</li>
<li>Most court decisions, and government reports, audits and inquiries.</li>
<li>A small number of regulation files whose number does not match Justice Canada's list of regulations. They are left out rather than guessed at.</li>
</ul>
<h2>How laws are dated</h2>
<p><strong>Enacted.</strong> The year an Act was passed comes from its own file: the date of assent where the file gives it, otherwise the year in its citation, such as "2019, c. 10". Nothing is estimated.</p>
<p><strong>Acts with no year.</strong> {missing} Acts give no year in their files, for example the Access to Information Act, which is cited only by its chapter in the Revised Statutes of Canada, 1985. They are listed with an empty year and left out of the <a href="{timeline}">timeline</a> counts, which say so. They are not given the year 1985, because that revision brought together laws first passed earlier.</p>
<p><strong>Versions.</strong> Each version is a distinct text of the law. A version starts on the date of the most recent amendment it contains, as given in Justice Canada's files; where only a latest possible date is known, the page says "on or before". Earlier versions come from Justice Canada's point-in-time collection, which begins in 2003, so changes before then are not shown. The collection holds {versions} dated versions.</p>
<p><strong>Comparing versions.</strong> Where an Act has more than one version, each version can be compared with the one before it, from the Act's page. The comparison goes section by section and covers the wording only: amendment notes, headings and layout are not compared.</p>
<h2>How to read the counts</h2>
<p>The timeline counts Acts in force today by the decade in which they were passed. It does not measure progress: an Act may protect rights, restrict them, or only set up an office, and Acts that were later repealed are not counted at all. That is partly why earlier decades look emptier.</p>
<h2>How categories were assigned</h2>
<p>The 15 categories come from the project's taxonomy. Categories were suggested for each Act, with the help of AI, from the Act's title and stated purpose; {in_scope} of the {acts} Acts were found to be in scope. The project lead approved the suggestions on 22 December 2026. An Act can belong to more than one category. The 15th, environmental rights and justice, was added on 23 December 2026 with its own test: a law qualifies only if it recognizes an environmental right, addresses environmental harm that falls unequally on protected groups, or makes Indigenous peoples' rights a factor in environmental decisions.</p>
<p>Regulations take the categories of the Act they are made under, and their pages say so. The exception is eight broad Acts whose regulations mostly concern other subjects: the Broadcasting Act, the Canada Transportation Act, the Criminal Code, the Canada Elections Act, the Department of Employment and Social Development Act, the Canada Labour Code, the Public Service Employment Act and the Royal Canadian Mounted Police Act. Even so, a regulation may sit in a category that fits its Act better than it fits the regulation itself.</p>
<h2>Images</h2>
<p>The images on the history page and on some law pages come from Wikimedia Commons. Each one is in the public domain or under an open licence, and its author, licence and source are shown with it and listed on the <a href="{sources_images}">Sources</a> page. They were chosen to illustrate a law's subject; a picture is not evidence of what the law says.</p>
<h2>What AI did</h2>
<ul>
<li>It suggested the categories, which a person then approved.</li>
<li>It chose the images and wrote their descriptions.</li>
<li>It helped write the software that collects, checks and publishes the laws, and the wording of this site.</li>
<li>It wrote the research profile of the Accessible Canada Act, a summary of what the Act sets out. Every point links to the sections it comes from, and the site will not build if a cited section disappears from the current text.</li>
</ul>
<p>The text of the laws, their dates and their versions come from the sources, not from AI. The project's rules allow AI-written research on this site provided every statement links to its source in the collection. The "At a glance" boxes, quoted purpose sections and lists of parts on law pages are taken directly from the laws' files, not written by AI.</p>
<h2>The text of the laws</h2>
<p>The text shown is converted from Justice Canada's XML files and is not the official version. Editorial material, such as lists of recent amendments, is left out. For legal purposes, use the official text linked from each page.</p>
{errors}""",
    "fr": """
<p>Cette page explique ce que contient la collection, comment ses dates et ses catégories ont été établies, et quelles sont ses lacunes. Elle décrit la collection telle qu'elle a été produite le {built}.</p>
<h2>Ce que contient la collection</h2>
<p>Toutes les lois et tous les règlements fédéraux que Justice Canada publie sous forme codifiée sur le site Web de la législation, en français et en anglais : {acts} lois et {regs} règlements. Ils y sont tous, pas seulement ceux qui portent sur l'égalité ou les droits de la personne; les <a href="{categories}">catégories</a> indiquent lesquels concernent ces sujets.</p>
<p>Les Lois constitutionnelles de 1867 et de 1982 et l'article 15 de la Charte dans sa version adoptée proviennent de legislation.gov.uk, et quelques décisions judiciaires sont saisies à la main avec leur référence. Chaque document indique sa <a href="{sources}">source</a>.</p>
<h2>Ce qui n'y figure pas encore</h2>
<ul>
<li>Les lois abrogées ou expirées. La codification de Justice Canada porte sur les lois en vigueur : les lois qui n'existent plus sont donc absentes. La collection ne peut pas encore montrer comment un droit a été restreint ou retiré, et elle n'est pas encore une histoire complète depuis 1867.</li>
<li>Les projets de loi. Les projets de loi déposés au Parlement, y compris ceux qui n'ont jamais été adoptés, sont conservés en privé, mais les conditions de LEGISinfo ne permettent pas de les reproduire ici sans autorisation.</li>
<li>Le droit provincial, territorial et municipal.</li>
<li>La plupart des décisions judiciaires, ainsi que les rapports, vérifications et enquêtes du gouvernement.</li>
<li>Un petit nombre de fichiers de règlements dont le numéro ne correspond pas à la liste des règlements de Justice Canada. Ils sont écartés plutôt que devinés.</li>
</ul>
<h2>Comment les lois sont datées</h2>
<p><strong>Édictée.</strong> L'année d'adoption d'une loi provient de son propre fichier : la date de sanction lorsque le fichier l'indique, sinon l'année de sa référence, par exemple « 2019, ch. 10 ». Rien n'est estimé.</p>
<p><strong>Lois sans année.</strong> {missing} lois n'indiquent aucune année dans leurs fichiers, par exemple la Loi sur l'accès à l'information, citée seulement par son chapitre dans les Lois révisées du Canada (1985). Elles figurent avec une année vide et sont exclues des chiffres de la <a href="{timeline}">chronologie</a>, qui le précise. L'année 1985 ne leur est pas attribuée, car cette révision a regroupé des lois adoptées plus tôt.</p>
<p><strong>Versions.</strong> Chaque version est un texte distinct de la loi. Une version commence à la date de la modification la plus récente qu'elle contient, selon les fichiers de Justice Canada; lorsque seule une date limite est connue, la page indique « au plus tard le ». Les versions antérieures proviennent de la collection de versions antérieures de Justice Canada, qui commence en 2003 : les modifications plus anciennes ne sont donc pas montrées. La collection compte {versions} versions datées.</p>
<p><strong>Comparer les versions.</strong> Lorsqu'une loi compte plusieurs versions, chacune peut être comparée à la précédente depuis la page de la loi. La comparaison se fait article par article et porte seulement sur le libellé : les notes de modification, les intertitres et la mise en page ne sont pas comparés.</p>
<h2>Comment lire les chiffres</h2>
<p>La chronologie compte les lois en vigueur aujourd'hui selon la décennie de leur adoption. Elle ne mesure pas le progrès : une loi peut protéger des droits, les restreindre ou seulement créer un organisme, et les lois abrogées par la suite ne sont pas comptées du tout. C'est en partie pourquoi les décennies anciennes paraissent moins remplies.</p>
<h2>Comment les catégories ont été attribuées</h2>
<p>Les 15 catégories proviennent de la taxonomie du projet. Des catégories ont été proposées pour chaque loi, avec l'aide de l'IA, à partir de son titre et de son objet; {in_scope} des {acts} lois ont été jugées pertinentes. La personne responsable du projet a approuvé les propositions le 22 décembre 2026. Une loi peut appartenir à plusieurs catégories. La quinzième, droits environnementaux et justice environnementale, a été ajoutée le 23 décembre 2026 avec son propre critère : une loi n'y entre que si elle reconnaît un droit environnemental, traite de torts environnementaux qui touchent de façon inégale des groupes protégés, ou fait des droits des peuples autochtones un facteur des décisions environnementales.</p>
<p>Les règlements prennent les catégories de la loi en vertu de laquelle ils sont pris, et leurs pages l'indiquent. Font exception huit lois de portée générale dont les règlements portent surtout sur d'autres sujets : la Loi sur la radiodiffusion, la Loi sur les transports au Canada, le Code criminel, la Loi électorale du Canada, la Loi sur le ministère de l'Emploi et du Développement social, le Code canadien du travail, la Loi sur l'emploi dans la fonction publique et la Loi sur la Gendarmerie royale du Canada. Même ainsi, un règlement peut se trouver dans une catégorie qui convient mieux à sa loi qu'à lui-même.</p>
<h2>Images</h2>
<p>Les images de la page d'histoire et de certaines pages de lois proviennent de Wikimedia Commons. Chacune est du domaine public ou sous une licence ouverte; son auteur, sa licence et sa source sont indiqués avec elle et sur la page <a href="{sources_images}">Sources</a>. Elles ont été choisies pour illustrer le sujet d'une loi; une image ne prouve pas ce que dit la loi.</p>
<h2>Ce que l'IA a fait</h2>
<ul>
<li>Elle a proposé les catégories, qu'une personne a ensuite approuvées.</li>
<li>Elle a choisi les images et rédigé leurs descriptions.</li>
<li>Elle a aidé à écrire le logiciel qui recueille, vérifie et publie les lois, ainsi que les textes de ce site.</li>
<li>Elle a rédigé le profil de recherche de la Loi canadienne sur l'accessibilité, un résumé de ce que prévoit la loi. Chaque point renvoie aux articles dont il provient, et le site ne peut être produit si un article cité disparaît du texte actuel.</li>
</ul>
<p>Le texte des lois, leurs dates et leurs versions proviennent des sources, pas de l'IA. Les règles du projet permettent de publier sur ce site des recherches rédigées par l'IA, à condition que chaque affirmation renvoie à sa source dans la collection. Les encadrés « En bref », les articles d'objet cités et les listes de parties des pages de lois sont tirés directement des fichiers des lois, et non rédigés par l'IA.</p>
<h2>Le texte des lois</h2>
<p>Le texte affiché est converti à partir des fichiers XML de Justice Canada et n'est pas la version officielle. Les éléments éditoriaux, comme les listes de modifications récentes, sont omis. À des fins juridiques, consultez le texte officiel indiqué sur chaque page.</p>
{errors}""",
}


# -- site structure and home page (December 2026) ------------------------------
T["en"].update({
    "nav": {"categories": "Topics and rights", "acts": "Acts", "regulations": "Regulations", "constitution": "Courts and constitutional rights",
            "timeline": "Timeline and milestones", "jurisdictions": "Provinces and territories", "sources": "Sources", "coverage": "Coverage and limitations",
            "methods": "Methodology", "about": "About the project", "report": "Report an error", "explore": "Explore the record",
            "gaps": "Progress and gaps", "research": "Research"},
    "groups": {"explore": "Explore", "across": "Across Canada", "gaps": "Progress and gaps", "research": "Research", "about": "About"},
    "subnav_label": "In this section",
    "categories_title": "Topics and rights",
    "constitution_title": "Courts and constitutional rights",
    "timeline_title": "Timeline and historical milestones",
    "methods_title": "Methodology and limitations",
    "about_title": "About the project",
    "meta_description": "An open, bilingual record of Canadian laws, decisions and history on rights, equality and accessibility, from 1867 to today, and of the gaps that remain.",
    "hero_q": "How far have we come, and how far do we still have to go?",
    "hero_intro": "Explore the laws, decisions and historical events that have shaped rights, equality and accessibility in Canada, from Confederation to today.",
    "cta_explore": "Explore the record", "cta_timeline": "See the timeline",
    "unfinished_h": "What “unfinished” means",
    "unfinished": ["Canada's history of rights and equality is not a straight line of progress. Laws have protected and excluded, expanded rights and restricted them, created obligations and sometimes failed to deliver on their promises.",
                   "Canada's Unfinished Record documents that history, and begins to examine the distance between what is recognized in law and what happens in practice."],
    "paths_h": "Four ways in",
    "paths": [["explore", "Rights and legislation", "Federal Acts, regulations, constitutional texts and court decisions, with every version we hold."],
              ["timeline", "History and change", "Landmark laws, amendments and decisions, decade by decade."],
              ["jurisdictions", "Across Canada", "Federal, provincial, territorial and municipal sources, and what each one lets us do."],
              ["gaps", "Progress and gaps", "Four separate questions for a right: is it recognized, what does the law require, is it enforced, and what happens in practice?"]],
    "topics_h": "Explore by topic",
    "topics_intro": "A law can concern more than one topic, so these counts overlap and do not add up to a total.",
    "topics_all": "All topics",
    "periods_h": "Canada's history of change",
    "periods_intro": "These periods are editorial groupings to help you find your way. Change did not happen evenly, and not every change was progress.",
    "periods": [[1867, 1949, "Confederation, constitutional foundations, exclusionary legislation and early rights movements."],
                [1950, 1981, "Human rights legislation, changing citizenship and expanding legal protections."],
                [1982, 1999, "The Charter, constitutional equality rights and new federal protections."],
                [2000, 2019, "Marriage equality, gender identity protections and accessibility legislation."],
                [2020, None, "New commitments, continuing debates and implementation challenges."]],
    "period_today": "today",
    "period_n": "{n} entries in the timeline",
    "period_n_one": "1 entry in the timeline",
    "period_none": "No entries in the timeline yet",
    "timeline_all": "The complete timeline",
    "gap_h": "The gap between law and reality",
    "gap_intro": "A right can be written into law and still be out of reach. The record keeps four questions apart rather than combining them into a score.",
    "gap_qs": [["Recognition", "Has the right or principle been formally recognized?"],
               ["Legal obligations", "What responsibilities does the law place on governments and institutions?"],
               ["Implementation and enforcement", "Are those obligations carried out, monitored and enforced?"],
               ["Documented outcomes", "What does available evidence say about people's experiences and outcomes?"]],
    "gap_more": "The framework and its first worked example",
    "canada_h": "Across Canada",
    "canada_text": "Federal law is collected in full. For the 10 provinces and 3 territories, the record shows where the official texts are and links to them: {linked} laws and agencies are listed so far. {cities} are part of a municipal pilot.",
    "canada_map": "Open the map of provinces and territories",
    "and": "and",
    "latest_h": "Latest additions",
    "latest_profile": "Research profile written: {title}",
    "latest_coverage": "Provincial, territorial and municipal sources reviewed",
    "latest_linked": "{n} provincial laws and agencies listed with links",
    "latest_version": "New version in force: {title}",
    "latest_note": "Versions are dated from when they took effect.",
    "transp_h": "What the record holds, and what it doesn't",
    "transp": ["{acts} federal Acts and {regs} regulations: every federal one in force, in English and French, with {versions} dated versions. They are not all rights laws: {topical} of them are classified under at least one topic.",
               "Full text is held only for federal law. Provincial, territorial and municipal records are listed with a link to the official source, until their terms of use are read and allow copying.",
               "Each source's terms of use, and the licence for the project's own text, are on the Sources page. How records are collected and classified, including what AI did, is set out in the methodology.",
               "Missing for now: repealed and expired laws, most court decisions, and provincial and municipal texts.",
               "Built {built}. Provincial, territorial and municipal sources last reviewed {checked}."],
    "contribute_h": "Help improve the record",
    "contribute": "This project is a work in progress. Canada's legal history is vast, fragmented and constantly changing. If you find a missing record, an incorrect date or an important source, help improve the public record.",
    "explore_intro": "Every record the project holds, by topic, by kind of law and over time.",
    "explore_desc": {"categories": "Laws grouped by the area of equality, human rights or accessibility they concern.",
                     "acts": "Every federal Act in force, in English and French, with its versions.",
                     "regulations": "Every federal regulation in force, linked to the Act it is made under.",
                     "constitution": "The Constitution Acts, the Charter's equality rights and court decisions, kept apart by kind.",
                     "timeline": "When laws were made and changed, with landmark decisions, decade by decade."},
    "explore_n": {"categories": "{n} topics", "acts": "{n} Acts", "regulations": "{n} regulations", "constitution": "{n} records", "timeline": "{n} entries"},
    "research_title": "Research",
    "research_intro": "Where the information comes from, what the record covers and leaves out, and how it was made.",
    "research_desc": {"sources": "The organizations the records come from, and the terms each one sets.",
                      "coverage": "Which governments and kinds of record are included, which are not, and why.",
                      "methods": "How records are collected, compared and classified, and the limits of each step."},
    "gaps_title": "Progress and gaps",
    "gaps_intro": "A law can recognize a right without anyone being able to rely on it. This section asks four separate questions about a right, and keeps the answers apart.",
    "gaps_why_h": "Why there is no score",
    "gaps_why": "A single score for how equal or accessible Canada is would hide the differences between communities, jurisdictions and periods, and the evidence is uneven. Each question is answered on its own, with its sources, or marked as not yet researched.",
    "gaps_example_h": "Worked example: the Accessible Canada Act",
    "gaps_example_intro": "Drawn from the Act's research profile, which cites the sections it relies on. Read the full profile on the Act's page.",
    "gaps_example_link": "The Accessible Canada Act and its full research profile",
    "gaps_not_yet": "Not yet researched.",
    "gaps_outcomes_none": "Not yet researched: no implementation reports, decisions or criticism have been reviewed for this Act.",
    "gaps_others": "No other law has been examined this way yet.",
    "gaps_suggest": "Suggest a law to examine",
    "footer_name": "Canada's Unfinished Record: the evolving history of rights, equality, and justice in Canada.",
})
T["fr"].update({
    "nav": {"categories": "Thèmes et droits", "acts": "Lois", "regulations": "Règlements", "constitution": "Tribunaux et droits constitutionnels",
            "timeline": "Chronologie et jalons", "jurisdictions": "Provinces et territoires", "sources": "Sources", "coverage": "Couverture et limites",
            "methods": "Méthodologie", "about": "À propos du projet", "report": "Signaler une erreur", "explore": "Explorer le dossier",
            "gaps": "Progrès et écarts", "research": "Recherche"},
    "groups": {"explore": "Explorer", "across": "Partout au Canada", "gaps": "Progrès et écarts", "research": "Recherche", "about": "À propos"},
    "subnav_label": "Dans cette section",
    "categories_title": "Thèmes et droits",
    "constitution_title": "Tribunaux et droits constitutionnels",
    "timeline_title": "Chronologie et jalons historiques",
    "methods_title": "Méthodologie et limites",
    "about_title": "À propos du projet",
    "meta_description": "Un dossier ouvert et bilingue des lois, des décisions et de l'histoire du Canada en matière de droits, d'égalité et d'accessibilité, de 1867 à aujourd'hui, et des écarts qui subsistent.",
    "hero_q": "Quel chemin avons-nous parcouru, et quel chemin reste-t-il à faire?",
    "hero_intro": "Explorez les lois, les décisions et les événements historiques qui ont façonné les droits, l'égalité et l'accessibilité au Canada, de la Confédération à aujourd'hui.",
    "cta_explore": "Explorer le dossier", "cta_timeline": "Voir la chronologie",
    "unfinished_h": "Ce que veut dire « inachevé »",
    "unfinished": ["L'histoire des droits et de l'égalité au Canada n'est pas une ligne droite vers le progrès. Des lois ont protégé et exclu, élargi des droits et les ont restreints, créé des obligations et parfois manqué à leurs promesses.",
                   "Canada's Unfinished Record documente cette histoire et commence à examiner l'écart entre ce que reconnaît le droit et ce qui se passe dans les faits."],
    "paths_h": "Quatre portes d'entrée",
    "paths": [["explore", "Droits et législation", "Lois et règlements fédéraux, textes constitutionnels et décisions judiciaires, avec toutes les versions que nous conservons."],
              ["timeline", "Histoire et changement", "Lois marquantes, modifications et décisions, décennie par décennie."],
              ["jurisdictions", "Partout au Canada", "Sources fédérales, provinciales, territoriales et municipales, et ce que chacune nous permet de faire."],
              ["gaps", "Progrès et écarts", "Quatre questions distinctes sur un droit : est-il reconnu, qu'exige la loi, est-il appliqué, et que se passe-t-il dans les faits?"]],
    "topics_h": "Explorer par thème",
    "topics_intro": "Une loi peut toucher plus d'un thème : ces nombres se recoupent et ne s'additionnent pas.",
    "topics_all": "Tous les thèmes",
    "periods_h": "L'histoire du changement au Canada",
    "periods_intro": "Ces périodes sont des regroupements éditoriaux pour vous aider à vous repérer. Le changement ne s'est pas fait de façon égale, et tout changement n'a pas été un progrès.",
    "periods": [[1867, 1949, "Confédération, fondements constitutionnels, lois d'exclusion et premiers mouvements pour les droits."],
                [1950, 1981, "Lois sur les droits de la personne, évolution de la citoyenneté et protections juridiques élargies."],
                [1982, 1999, "La Charte, les droits constitutionnels à l'égalité et de nouvelles protections fédérales."],
                [2000, 2019, "Mariage entre personnes de même sexe, protection de l'identité de genre et lois sur l'accessibilité."],
                [2020, None, "Nouveaux engagements, débats en cours et difficultés de mise en œuvre."]],
    "period_today": "aujourd'hui",
    "period_n": "{n} entrées dans la chronologie",
    "period_n_one": "1 entrée dans la chronologie",
    "period_none": "Aucune entrée dans la chronologie pour l'instant",
    "timeline_all": "La chronologie complète",
    "gap_h": "L'écart entre le droit et la réalité",
    "gap_intro": "Un droit peut être inscrit dans la loi et rester hors de portée. Le dossier garde quatre questions séparées plutôt que de les réunir en une note.",
    "gap_qs": [["Reconnaissance", "Le droit ou le principe a-t-il été reconnu officiellement?"],
               ["Obligations juridiques", "Quelles responsabilités la loi impose-t-elle aux gouvernements et aux institutions?"],
               ["Mise en œuvre et application", "Ces obligations sont-elles remplies, surveillées et appliquées?"],
               ["Résultats documentés", "Que disent les données disponibles sur l'expérience des personnes et les résultats?"]],
    "gap_more": "Le cadre et son premier exemple détaillé",
    "canada_h": "Partout au Canada",
    "canada_text": "Le droit fédéral est recueilli en entier. Pour les 10 provinces et les 3 territoires, le dossier indique où se trouvent les textes officiels et y renvoie : {linked} lois et organismes sont inscrits jusqu'ici. {cities} font partie d'un projet pilote municipal.",
    "canada_map": "Ouvrir la carte des provinces et territoires",
    "and": "et",
    "latest_h": "Derniers ajouts",
    "latest_profile": "Profil de recherche rédigé : {title}",
    "latest_coverage": "Sources provinciales, territoriales et municipales examinées",
    "latest_linked": "{n} lois et organismes provinciaux inscrits avec un lien",
    "latest_version": "Nouvelle version en vigueur : {title}",
    "latest_note": "Les versions sont datées de leur entrée en vigueur.",
    "transp_h": "Ce que contient le dossier, et ce qu'il ne contient pas",
    "transp": ["{acts} lois et {regs} règlements fédéraux : tous ceux qui sont en vigueur, en français et en anglais, avec {versions} versions datées. Ce ne sont pas toutes des lois sur les droits : {topical} d'entre eux sont classés sous au moins un thème.",
               "Le texte intégral n'est conservé que pour le droit fédéral. Les textes provinciaux, territoriaux et municipaux sont inscrits avec un lien vers la source officielle, tant que leurs conditions d'utilisation n'ont pas été lues et ne permettent pas la copie.",
               "Les conditions d'utilisation de chaque source, et la licence du texte propre au projet, se trouvent à la page Sources. La façon dont les textes sont recueillis et classés, y compris ce qu'a fait l'IA, est décrite dans la méthodologie.",
               "Manquent pour l'instant : les lois abrogées et expirées, la plupart des décisions judiciaires, et les textes provinciaux et municipaux.",
               "Généré le {built}. Sources provinciales, territoriales et municipales examinées pour la dernière fois le {checked}."],
    "contribute_h": "Aider à améliorer le dossier",
    "contribute": "Ce projet est en cours. L'histoire juridique du Canada est vaste, fragmentée et en constante évolution. Si vous trouvez un texte manquant, une date erronée ou une source importante, aidez à améliorer ce dossier public.",
    "explore_intro": "Tous les textes que le projet conserve, par thème, par type de texte et dans le temps.",
    "explore_desc": {"categories": "Les lois regroupées selon le domaine de l'égalité, des droits de la personne ou de l'accessibilité qu'elles touchent.",
                     "acts": "Toutes les lois fédérales en vigueur, en français et en anglais, avec leurs versions.",
                     "regulations": "Tous les règlements fédéraux en vigueur, reliés à leur loi habilitante.",
                     "constitution": "Les lois constitutionnelles, les droits à l'égalité de la Charte et des décisions judiciaires, classés par type.",
                     "timeline": "Quand les lois ont été adoptées et modifiées, avec les décisions marquantes, décennie par décennie."},
    "explore_n": {"categories": "{n} thèmes", "acts": "{n} lois", "regulations": "{n} règlements", "constitution": "{n} textes", "timeline": "{n} entrées"},
    "research_title": "Recherche",
    "research_intro": "D'où vient l'information, ce que le dossier couvre et laisse de côté, et comment il a été constitué.",
    "research_desc": {"sources": "Les organismes d'où proviennent les textes, et les conditions fixées par chacun.",
                      "coverage": "Quels gouvernements et types de textes sont inclus, lesquels ne le sont pas, et pourquoi.",
                      "methods": "Comment les textes sont recueillis, comparés et classés, et les limites de chaque étape."},
    "gaps_title": "Progrès et écarts",
    "gaps_intro": "Une loi peut reconnaître un droit sans que personne puisse s'en prévaloir. Cette section pose quatre questions distinctes sur un droit et garde les réponses séparées.",
    "gaps_why_h": "Pourquoi il n'y a pas de note",
    "gaps_why": "Une note unique mesurant l'égalité ou l'accessibilité au Canada masquerait les différences entre communautés, compétences et périodes, et les données sont inégales. Chaque question reçoit sa propre réponse, avec ses sources, ou est indiquée comme pas encore étudiée.",
    "gaps_example_h": "Exemple détaillé : la Loi canadienne sur l'accessibilité",
    "gaps_example_intro": "Tiré du profil de recherche de la loi, qui cite les articles sur lesquels il s'appuie. Lisez le profil complet sur la page de la loi.",
    "gaps_example_link": "La Loi canadienne sur l'accessibilité et son profil de recherche complet",
    "gaps_not_yet": "Pas encore étudié.",
    "gaps_outcomes_none": "Pas encore étudié : aucun rapport de mise en œuvre, aucune décision ni critique n'a été examiné pour cette loi.",
    "gaps_others": "Aucune autre loi n'a encore été examinée de cette façon.",
    "gaps_suggest": "Proposer une loi à examiner",
    "footer_name": "Canada's Unfinished Record : l'histoire en évolution des droits, de l'égalité et de la justice au Canada.",
})


# -- every item of the proposed navigation (December 2026) ---------------------
T["en"]["nav"].update({"records": "All records", "categories": "Topics and rights", "legislation": "Legislation and regulations",
                       "constitution": "Courts and decisions", "timeline": "Historical milestones",
                       "federal": "Federal", "jurisdictions": "Provincial and territorial", "municipal": "Municipal", "comparison": "Jurisdiction comparison",
                       "implementation": "Implementation and enforcement", "commitments": "Accessibility and equality commitments",
                       "change": "Historical change", "unresolved": "What remains unresolved",
                       "sources": "Sources and collections", "data": "Data and downloads",
                       "about": "Project purpose", "principles": "Editorial principles", "report": "Contribute or report an error"})
T["fr"]["nav"].update({"records": "Tous les textes", "categories": "Thèmes et droits", "legislation": "Lois et règlements",
                       "constitution": "Tribunaux et décisions", "timeline": "Jalons historiques",
                       "federal": "Fédéral", "jurisdictions": "Provinces et territoires", "municipal": "Municipal", "comparison": "Comparaison des compétences",
                       "implementation": "Mise en œuvre et application", "commitments": "Engagements en matière d'accessibilité et d'égalité",
                       "change": "Changement historique", "unresolved": "Ce qui reste à résoudre",
                       "sources": "Sources et collections", "data": "Données et téléchargements",
                       "about": "Objet du projet", "principles": "Principes éditoriaux", "report": "Contribuer ou signaler une erreur"})
T["en"].update({
    "explore_desc": {"records": "Every Act, regulation, constitutional text and decision in one list you can filter.",
                     "categories": "Laws grouped by the area of equality, human rights or accessibility they concern.",
                     "legislation": "Federal Acts and regulations in force, in English and French, with their versions.",
                     "constitution": "The Constitution Acts, the Charter's equality rights and court decisions, kept apart by kind.",
                     "timeline": "When laws were made and changed, with landmark decisions, decade by decade."},
    "explore_n": {"records": "{n} records", "categories": "{n} topics", "legislation": "{n} Acts and regulations", "constitution": "{n} records", "timeline": "{n} entries"},
    "records_title": "All records",
    "records_intro": "Every record the project holds, in one list. Filter it by title, number, kind or topic.",
    "col_rkind": "Kind", "col_year": "Year", "col_topics": "Topics",
    "kind_names": {"act": "Act", "regulation": "Regulation", "constitutional_provision": "Constitutional text", "constitutional_amendment": "Constitutional amendment",
                   "court_decision": "Court decision", "international_convention": "International convention"},
    "legislation_title": "Legislation and regulations",
    "legislation_intro": "Federal Acts are passed by Parliament; regulations are made under an Act and carry out its details. Both are held in full, in English and French, with each dated version.",
    "legislation_topical": "{n} of them are classified under at least one topic.",
    "legislation_desc": {"acts": "Every federal Act in force, with its chapter, year and versions.", "regulations": "Every federal regulation in force, linked to the Act it is made under."},
    "across_federal_title": "Federal",
    "federal_intro": "Parliament makes laws for all of Canada in the areas the Constitution gives it. Federal law is the one part of the record held in full.",
    "federal_held": "What the record holds",
    "federal_items": ["{acts} Acts and {regs} regulations in force, in English and French, with {versions} dated versions.",
                      "{consti} constitutional texts and court decisions.",
                      "{topical} Acts and regulations classified under at least one topic."],
    "federal_source": "Source: the Justice Laws Website, published by the Department of Justice under the Open Government Licence – Canada.",
    "federal_key": "Key federal rights laws in the record",
    "municipal_title": "Municipal",
    "municipal_intro": "Cities and towns make by-laws and policies under powers given by their province. The record starts with a pilot of three cities, one in each pilot province.",
    "municipal_none": "No municipal sources are registered yet.",
    "municipal_next": "Other municipalities have not been researched yet.",
    "comparison_title": "Jurisdiction comparison",
    "comparison_intro": "The same questions for every government: is its human rights law listed, is its accessibility law listed, is a commission or tribunal listed, and what does its legislation source allow?",
    "cmp_hr": "Human rights law", "cmp_acc": "Accessibility law", "cmp_agency": "Commission or tribunal", "cmp_access": "Automated reading", "cmp_model": "How the source is used",
    "cmp_not_listed": "Not yet listed",
    "cmp_note": "“Not yet listed” means the project has not researched it yet, not that the jurisdiction has no such law or body.",
    "gaps_landing_intro": "A law can recognize a right without anyone being able to rely on it. This section keeps four questions apart, and is open about how much of it has been researched so far.",
    "gaps_desc": {"implementation": "The four questions, and the Accessible Canada Act worked through them.",
                  "commitments": "What laws with a topic say they are for, quoted from their purpose sections.",
                  "change": "When laws with a topic were made and changed, by decade.",
                  "unresolved": "What the record cannot answer yet, and why."},
    "impl_title": "Implementation and enforcement",
    "commit_title": "Accessibility and equality commitments",
    "commit_intro": "A law's purpose section states what it sets out to do. These are quoted from the Acts classified under a topic, in the language of this page where it exists. They are commitments in the law's own words, not evidence that they were met.",
    "commit_cite": "Purpose, s. {label}",
    "commit_missing": "{n} other Acts with a topic have no section that states their purpose.",
    "commit_notext": "Purpose sections are shown when the law texts are built.",
    "change_title": "Historical change",
    "change_intro": "How often laws with a topic were made and changed, decade by decade. New versions are counted from {first}, the earliest version the record holds, so earlier amendments are missing.",
    "change_col_decade": "Decade", "change_col_acts": "Acts enacted", "change_col_versions": "New versions in force", "change_col_other": "Constitutional texts and decisions",
    "change_figures": "Topics by decade",
    "unres_title": "What remains unresolved",
    "unres_intro": "What the record cannot answer yet. Each item is a gap in the research, not a finding about Canada.",
    "unres_questions": "Questions not yet researched",
    "unres_q_items": ["For the Accessible Canada Act, documented outcomes: no implementation reports, decisions or criticism have been reviewed.",
                      "For every other law, all four questions: recognition, obligations, implementation and enforcement, and outcomes."],
    "unres_sources": "Sources that could not be read",
    "unres_blocked": "Refused automated reading: {names}.",
    "unres_unavailable": "Did not respond when checked: {names}.",
    "unres_terms": "Terms of use not yet read: {n} of {total} sources.",
    "unres_missing": "Records not in the collection",
    "unres_missing_items": ["Repealed and expired federal laws, so laws that restricted rights and were later removed are mostly absent.",
                            "Most court and tribunal decisions.",
                            "The text of provincial, territorial and municipal laws, which are listed with links only."],
    "unres_empty": "Research profile sections left empty",
    "unres_empty_item": "{law}: {section}",
    "research_desc": {"sources": "The organizations the records come from, and the terms each one sets.",
                      "coverage": "Which governments and kinds of record are included, which are not, and why.",
                      "methods": "How records are collected, compared and classified, and the limits of each step.",
                      "data": "The record's lists as CSV and JSON files, free to reuse."},
    "data_title": "Data and downloads",
    "data_intro": "The lists behind this site, as plain files. The project's own data is under CC BY 4.0; each law keeps its source's terms, and federal law information is under the Open Government Licence – Canada.",
    "data_col_file": "File", "data_col_what": "What it holds", "data_col_size": "Size",
    "data_files": {"records.csv": "Every record: identifier, kind, titles in English and French, year, number of versions, topics and its pages on this site.",
                   "topics.csv": "The topics, in English and French, with how many records each has.",
                   "coverage.csv": "The provincial, territorial and municipal source register: what each source is, whether it could be read and how it is used.",
                   "linked-records.csv": "Provincial laws and agencies listed with a link to their official source.",
                   "canada-map.json": "Simplified province and territory borders used by the map, from Natural Earth (public domain)."},
    "data_note": "Files are rebuilt each time the site is published.",
    "principles_title": "Editorial principles",
    "principles_intro": "The rules the record is built by.",
    "principles": [["Show the record, not a verdict", "There is no score for how equal or accessible Canada is. Questions are answered separately, each with its sources."],
                   ["Not every change is progress", "Laws have excluded and restricted as well as protected. The record aims to include both, and says where it cannot yet."],
                   ["Cite the text", "Every point in a research profile links to the section of the law it relies on."],
                   ["Say what is not known", "Gaps are marked “not yet researched” or “not yet listed” rather than left blank."],
                   ["The official version governs", "This is not an official publication. Every law links to its official source."],
                   ["Respect each source's terms", "Where terms do not allow copying, the record links instead. When a site refuses automated reading, that is recorded and respected, never worked around."],
                   ["English and French", "Everything is published in both languages. A text that exists in only one is marked with its language."],
                   ["Be open about AI", "What AI did, and what people decided, is set out in the methodology."],
                   ["Correct in the open", "Anyone can report an error or suggest a record, and corrections are made publicly."]],
})
T["fr"].update({
    "explore_desc": {"records": "Toutes les lois, tous les règlements, textes constitutionnels et décisions dans une seule liste filtrable.",
                     "categories": "Les lois regroupées selon le domaine de l'égalité, des droits de la personne ou de l'accessibilité qu'elles touchent.",
                     "legislation": "Les lois et règlements fédéraux en vigueur, en français et en anglais, avec leurs versions.",
                     "constitution": "Les lois constitutionnelles, les droits à l'égalité de la Charte et des décisions judiciaires, classés par type.",
                     "timeline": "Quand les lois ont été adoptées et modifiées, avec les décisions marquantes, décennie par décennie."},
    "explore_n": {"records": "{n} textes", "categories": "{n} thèmes", "legislation": "{n} lois et règlements", "constitution": "{n} textes", "timeline": "{n} entrées"},
    "records_title": "Tous les textes",
    "records_intro": "Tous les textes que conserve le projet, dans une seule liste. Filtrez-la par titre, numéro, type ou thème.",
    "col_rkind": "Type", "col_year": "Année", "col_topics": "Thèmes",
    "kind_names": {"act": "Loi", "regulation": "Règlement", "constitutional_provision": "Texte constitutionnel", "constitutional_amendment": "Modification constitutionnelle",
                   "court_decision": "Décision judiciaire", "international_convention": "Convention internationale"},
    "legislation_title": "Lois et règlements",
    "legislation_intro": "Les lois fédérales sont adoptées par le Parlement; les règlements sont pris en vertu d'une loi et en précisent l'application. Les deux sont conservés en entier, en français et en anglais, avec chaque version datée.",
    "legislation_topical": "{n} d'entre eux sont classés sous au moins un thème.",
    "legislation_desc": {"acts": "Toutes les lois fédérales en vigueur, avec leur chapitre, leur année et leurs versions.", "regulations": "Tous les règlements fédéraux en vigueur, reliés à leur loi habilitante."},
    "across_federal_title": "Fédéral",
    "federal_intro": "Le Parlement légifère pour tout le Canada dans les domaines que lui attribue la Constitution. Le droit fédéral est la seule partie du dossier conservée en entier.",
    "federal_held": "Ce que contient le dossier",
    "federal_items": ["{acts} lois et {regs} règlements en vigueur, en français et en anglais, avec {versions} versions datées.",
                      "{consti} textes constitutionnels et décisions judiciaires.",
                      "{topical} lois et règlements classés sous au moins un thème."],
    "federal_source": "Source : le site Web de la législation (Justice), publié par le ministère de la Justice sous la Licence du gouvernement ouvert – Canada.",
    "federal_key": "Principales lois fédérales sur les droits dans le dossier",
    "municipal_title": "Municipal",
    "municipal_intro": "Les villes adoptent des règlements municipaux et des politiques en vertu des pouvoirs que leur confère leur province. Le dossier commence par un projet pilote de trois villes, une par province pilote.",
    "municipal_none": "Aucune source municipale n'est encore inscrite.",
    "municipal_next": "Les autres municipalités n'ont pas encore été étudiées.",
    "comparison_title": "Comparaison des compétences",
    "comparison_intro": "Les mêmes questions pour chaque gouvernement : sa loi sur les droits de la personne est-elle inscrite, sa loi sur l'accessibilité l'est-elle, une commission ou un tribunal l'est-il, et que permet sa source législative?",
    "cmp_hr": "Loi sur les droits de la personne", "cmp_acc": "Loi sur l'accessibilité", "cmp_agency": "Commission ou tribunal", "cmp_access": "Lecture automatisée", "cmp_model": "Utilisation de la source",
    "cmp_not_listed": "Pas encore inscrit",
    "cmp_note": "« Pas encore inscrit » signifie que le projet ne l'a pas encore étudié, et non que la compétence n'a pas de loi ou d'organisme de ce type.",
    "gaps_landing_intro": "Une loi peut reconnaître un droit sans que personne puisse s'en prévaloir. Cette section garde quatre questions séparées, et indique clairement ce qui a été étudié jusqu'ici.",
    "gaps_desc": {"implementation": "Les quatre questions, appliquées à la Loi canadienne sur l'accessibilité.",
                  "commitments": "Ce que les lois classées sous un thème disent viser, cité de leur article d'objet.",
                  "change": "Quand les lois classées sous un thème ont été adoptées et modifiées, par décennie.",
                  "unresolved": "Ce à quoi le dossier ne peut pas encore répondre, et pourquoi."},
    "impl_title": "Mise en œuvre et application",
    "commit_title": "Engagements en matière d'accessibilité et d'égalité",
    "commit_intro": "L'article d'objet d'une loi énonce ce qu'elle vise. Ces extraits proviennent des lois classées sous un thème, dans la langue de cette page lorsqu'elle existe. Ce sont des engagements dans les mots de la loi, et non la preuve qu'ils ont été tenus.",
    "commit_cite": "Objet, art. {label}",
    "commit_missing": "{n} autres lois classées sous un thème n'ont pas d'article qui énonce leur objet.",
    "commit_notext": "Les articles d'objet s'affichent lorsque les textes des lois sont générés.",
    "change_title": "Changement historique",
    "change_intro": "À quelle fréquence les lois classées sous un thème ont été adoptées et modifiées, décennie par décennie. Les nouvelles versions sont comptées à partir de {first}, la plus ancienne version que conserve le dossier; les modifications antérieures manquent.",
    "change_col_decade": "Décennie", "change_col_acts": "Lois adoptées", "change_col_versions": "Nouvelles versions en vigueur", "change_col_other": "Textes constitutionnels et décisions",
    "change_figures": "Thèmes par décennie",
    "unres_title": "Ce qui reste à résoudre",
    "unres_intro": "Ce à quoi le dossier ne peut pas encore répondre. Chaque élément est une lacune de la recherche, et non une conclusion sur le Canada.",
    "unres_questions": "Questions pas encore étudiées",
    "unres_q_items": ["Pour la Loi canadienne sur l'accessibilité, les résultats documentés : aucun rapport de mise en œuvre, aucune décision ni critique n'a été examiné.",
                      "Pour toutes les autres lois, les quatre questions : reconnaissance, obligations, mise en œuvre et application, et résultats."],
    "unres_sources": "Sources qui n'ont pas pu être lues",
    "unres_blocked": "Lecture automatisée refusée : {names}.",
    "unres_unavailable": "Aucune réponse lors de la vérification : {names}.",
    "unres_terms": "Conditions d'utilisation pas encore lues : {n} sources sur {total}.",
    "unres_missing": "Textes absents de la collection",
    "unres_missing_items": ["Les lois fédérales abrogées et expirées : les lois qui ont restreint des droits puis ont été retirées sont donc presque toutes absentes.",
                            "La plupart des décisions des cours et des tribunaux administratifs.",
                            "Le texte des lois provinciales, territoriales et municipales, qui sont inscrites avec un lien seulement."],
    "unres_empty": "Sections de profils de recherche laissées vides",
    "unres_empty_item": "{law} : {section}",
    "research_desc": {"sources": "Les organismes d'où proviennent les textes, et les conditions fixées par chacun.",
                      "coverage": "Quels gouvernements et types de textes sont inclus, lesquels ne le sont pas, et pourquoi.",
                      "methods": "Comment les textes sont recueillis, comparés et classés, et les limites de chaque étape.",
                      "data": "Les listes du dossier en fichiers CSV et JSON, libres de réutilisation."},
    "data_title": "Données et téléchargements",
    "data_intro": "Les listes derrière ce site, en fichiers simples. Les données propres au projet sont sous CC BY 4.0; chaque loi conserve les conditions de sa source, et l'information sur les lois fédérales est sous la Licence du gouvernement ouvert – Canada.",
    "data_col_file": "Fichier", "data_col_what": "Contenu", "data_col_size": "Taille",
    "data_files": {"records.csv": "Tous les textes : identifiant, type, titres en anglais et en français, année, nombre de versions, thèmes et leurs pages sur ce site.",
                   "topics.csv": "Les thèmes, en anglais et en français, avec le nombre de textes de chacun.",
                   "coverage.csv": "Le registre des sources provinciales, territoriales et municipales : ce qu'est chaque source, si elle a pu être lue et comment elle est utilisée.",
                   "linked-records.csv": "Les lois et organismes provinciaux inscrits avec un lien vers leur source officielle.",
                   "canada-map.json": "Les frontières simplifiées des provinces et territoires utilisées par la carte, tirées de Natural Earth (domaine public)."},
    "data_note": "Les fichiers sont régénérés à chaque publication du site.",
    "principles_title": "Principes éditoriaux",
    "principles_intro": "Les règles selon lesquelles le dossier est constitué.",
    "principles": [["Montrer le dossier, pas un verdict", "Il n'y a pas de note mesurant l'égalité ou l'accessibilité au Canada. Les questions reçoivent chacune leur réponse, avec leurs sources."],
                   ["Tout changement n'est pas un progrès", "Des lois ont exclu et restreint autant que protégé. Le dossier vise à inclure les deux, et indique où il ne le peut pas encore."],
                   ["Citer le texte", "Chaque point d'un profil de recherche renvoie à l'article de la loi sur lequel il s'appuie."],
                   ["Dire ce qui n'est pas connu", "Les lacunes sont indiquées « pas encore étudié » ou « pas encore inscrit » plutôt que laissées vides."],
                   ["La version officielle fait foi", "Ce site n'est pas une publication officielle. Chaque loi renvoie à sa source officielle."],
                   ["Respecter les conditions de chaque source", "Lorsque les conditions ne permettent pas la copie, le dossier renvoie à la source. Lorsqu'un site refuse la lecture automatisée, c'est noté et respecté, jamais contourné."],
                   ["Français et anglais", "Tout est publié dans les deux langues. Un texte qui n'existe que dans une langue est marqué de sa langue."],
                   ["Transparence sur l'IA", "Ce qu'a fait l'IA, et ce que des personnes ont décidé, est décrit dans la méthodologie."],
                   ["Corriger publiquement", "Tout le monde peut signaler une erreur ou proposer un texte, et les corrections sont faites publiquement."]],
})


# Historical laws and court decisions entered one by one (research/curated/records.json).
for _lang, _w in {
    "en": {
        "historical_title": "Historical laws",
        "historical_intro": "Laws from before Justice Canada's collection begins, including laws that excluded people from immigrating or voting because of who they were.",
        "historical_note": "Each is listed from the page cited on it, a museum or government history, until the enacted text is added. Dates are years only for now, and the summaries are paraphrased from those pages.",
        "year_fact": "Year",
        "year_basis": {"court_decision": "The year of the law report citation. The date of the judgment is still to be entered from the decision.",
                       "historical_policy": "The year from the cited page. Assent and in-force dates are still to be entered from the enacted text."},
        "summary_note": "Paraphrased from the cited page. Not yet checked against the original text.",
        "summary_note_checked": "Paraphrased from the cited page and checked against it on {date}. Not yet checked against the original decision or enacted text.",
        "cited_source_hist": "Listed from",
        "categories_others": "Historical laws and court decisions",
        "categories_others_note": "Categories for these records are suggested from the cited pages and are waiting for the project lead's approval.",
        "categories_others_approved": "Categories for these records were suggested from the cited pages and approved by the project lead.",
    },
    "fr": {
        "historical_title": "Lois historiques",
        "historical_intro": "Des lois antérieures à la collection de Justice Canada, dont des lois qui excluaient des personnes de l'immigration ou du vote en raison de qui elles étaient.",
        "historical_note": "Chacune est inscrite d'après la page qui y est citée, l'histoire d'un musée ou d'un organisme public, jusqu'à ce que le texte édicté soit ajouté. Les dates ne sont pour l'instant que des années, et les résumés sont des paraphrases de ces pages.",
        "year_fact": "Année",
        "year_basis": {"court_decision": "L'année du recueil où la décision est publiée. La date du jugement reste à inscrire d'après la décision.",
                       "historical_policy": "L'année indiquée sur la page citée. Les dates de sanction et d'entrée en vigueur restent à inscrire d'après le texte édicté."},
        "summary_note": "Paraphrase de la page citée. Pas encore comparée au texte original.",
        "summary_note_checked": "Paraphrase de la page citée, comparée à celle-ci le {date}. Pas encore comparée à la décision ou au texte édicté d'origine.",
        "cited_source_hist": "Inscrite d'après",
        "categories_others": "Lois historiques et décisions judiciaires",
        "categories_others_note": "Les catégories de ces textes sont suggérées d'après les pages citées et attendent l'approbation du responsable du projet.",
        "categories_others_approved": "Les catégories de ces textes ont été suggérées d'après les pages citées et approuvées par le responsable du projet.",
    },
}.items():
    T[_lang].update(_w)
T["en"]["nav"]["historical"] = "Historical laws"
T["fr"]["nav"]["historical"] = "Lois historiques"
T["en"]["types"]["historical_policy"] = "Historical law"
T["fr"]["types"]["historical_policy"] = "Loi historique"
T["en"]["f_kinds"]["historical"] = "Historical laws"
T["fr"]["f_kinds"]["historical"] = "Lois historiques"
T["en"]["ev_kinds"]["historical"] = "Historical law"
T["fr"]["ev_kinds"]["historical"] = "Loi historique"
T["en"]["explore_desc"]["historical"] = "Laws from before 2003 that shaped who could immigrate and who could vote, including laws that excluded people."
T["fr"]["explore_desc"]["historical"] = "Des lois d'avant 2003 qui ont déterminé qui pouvait immigrer et qui pouvait voter, y compris des lois d'exclusion."
T["en"]["explore_n"]["historical"] = "{n} laws"
T["fr"]["explore_n"]["historical"] = "{n} lois"
T["en"]["explore_desc"]["records"] = "Every Act, regulation, historical law, constitutional text and decision in one list you can filter."
T["fr"]["explore_desc"]["records"] = "Toutes les lois, tous les règlements, lois historiques, textes constitutionnels et décisions dans une seule liste filtrable."
T["en"].update({
    "history_intro": "Acts, historical laws, constitutional texts and court decisions on equality, human rights and accessibility, in the order they happened. Choose a decade, a category or a kind of record to narrow the list.",
    "history_scope": "Everything here is federal. Many historical laws, bills and provincial law are not in the collection yet, so this is not yet a complete history. More in",
    "history_nocat": "Constitutional texts, and some court decisions, have no categories yet, so they appear only when all categories are shown.",
})
T["fr"].update({
    "history_intro": "Les lois, les lois historiques, les textes constitutionnels et les décisions judiciaires sur l'égalité, les droits de la personne et l'accessibilité, dans l'ordre où ils sont survenus. Choisissez une décennie, une catégorie ou un type de document pour réduire la liste.",
    "history_scope": "Tout ce qui figure ici est fédéral. Bien des lois historiques, les projets de loi et le droit provincial ne sont pas encore dans la collection : ce n'est donc pas encore une histoire complète. Pour en savoir plus :",
    "history_nocat": "Les textes constitutionnels, et certaines décisions judiciaires, n'ont pas encore de catégorie : ils n'apparaissent que lorsque toutes les catégories sont affichées.",
})


# Indian Act amendments, a tribunal decision, treaties, and what happened to each law afterwards (2026-12-23).
for _lang, _w in {
    "en": {
        "historical_intro": "Laws from before Justice Canada's collection begins, including laws that excluded people from immigrating or voting because of who they were, and amending Acts whose history the current text of a law does not show.",
        "historical_note": "Each is listed from the page cited on it, a museum or government history, until the enacted text is added. Dates are mostly years for now, and the summaries are paraphrased from those pages.",
        "constitution_intro": "The Constitution Acts as the UK Parliament enacted them, the Charter's equality section, court and tribunal decisions we cite, and the main UN human rights treaties Canada has joined.",
        "later_heading": "What came after",
        "later_record": "See {title}",
        "later_source": "(source)",
        "related_heading": "Related records",
        "categories_others": "Historical laws, decisions and treaties",
    },
    "fr": {
        "historical_intro": "Des lois antérieures à la collection de Justice Canada, dont des lois qui excluaient des personnes de l'immigration ou du vote en raison de qui elles étaient, et des lois modificatives dont le texte actuel d'une loi ne montre pas l'histoire.",
        "historical_note": "Chacune est inscrite d'après la page qui y est citée, l'histoire d'un musée ou d'un organisme public, jusqu'à ce que le texte édicté soit ajouté. Les dates ne sont pour la plupart que des années, et les résumés sont des paraphrases de ces pages.",
        "constitution_intro": "Les lois constitutionnelles telles qu'édictées par le Parlement du Royaume-Uni, l'article de la Charte sur l'égalité, les décisions judiciaires et de tribunaux citées, et les principaux traités des Nations Unies sur les droits de la personne auxquels le Canada est partie.",
        "later_heading": "Ce qui a suivi",
        "later_record": "Voir {title}",
        "later_source": "(source)",
        "related_heading": "Textes liés",
        "categories_others": "Lois historiques, décisions et traités",
    },
}.items():
    T[_lang].update(_w)
for _lang, _basis in {
    "en": {"tribunal_decision": "The year of the neutral citation. The date of the decision is still to be entered from the decision.",
           "international_convention": "The year Canada ratified or acceded to the treaty, from the cited page. The exact date is still to be entered from Canada's treaty record."},
    "fr": {"tribunal_decision": "L'année de la référence neutre. La date de la décision reste à inscrire d'après la décision.",
           "international_convention": "L'année où le Canada a ratifié le traité ou y a adhéré, selon la page citée. La date exacte reste à inscrire d'après le registre des traités du Canada."},
}.items():
    T[_lang]["year_basis"].update(_basis)
T["en"]["types"]["tribunal_decision"] = T["en"]["kind_names"]["tribunal_decision"] = "Tribunal decision"
T["fr"]["types"]["tribunal_decision"] = T["fr"]["kind_names"]["tribunal_decision"] = "Décision de tribunal"
T["en"]["kind_names"].setdefault("historical_policy", "Historical law")
T["fr"]["kind_names"].setdefault("historical_policy", "Loi historique")
T["en"]["f_kinds"]["decision"] = "Court and tribunal decisions"
T["fr"]["f_kinds"]["decision"] = "Décisions judiciaires et de tribunaux"
T["en"]["ev_kinds"]["decision"] = "Court or tribunal decision"
T["fr"]["ev_kinds"]["decision"] = "Décision judiciaire ou de tribunal"
T["en"]["explore_desc"]["historical"] = "Laws that shaped who could immigrate, vote or be registered under the Indian Act, including laws that excluded people, and what came after them."
T["fr"]["explore_desc"]["historical"] = "Des lois qui ont déterminé qui pouvait immigrer, voter ou être inscrit en vertu de la Loi sur les Indiens, y compris des lois d'exclusion, et ce qui a suivi."
T["en"]["explore_desc"]["constitution"] = "The Constitution Acts, the Charter's equality rights, court and tribunal decisions, and UN human rights treaties, kept apart by kind."
T["fr"]["explore_desc"]["constitution"] = "Les lois constitutionnelles, les droits à l'égalité de la Charte, des décisions judiciaires et de tribunaux, et des traités des Nations Unies, classés par type."


# Paged "All records", how to cite, and the updates feed (2026-12-23).
for _lang, _w in {
    "en": {
        "records_intro": "Every record the project holds, in alphabetical order, split into pages. The filter searches every page.",
        "records_pages": "Pages of all records",
        "records_page_of": "Page {i} of {n}, out of {total} records.",
        "records_filter_all": "Search all records by title, number, kind or topic",
        "records_more": "Showing the first {n}; add a word to narrow the list.",
        "cite_title": "How to cite",
        "cite_intro": "This site is a research collection, not an official publication. Cite it for what it adds (the summaries, profiles, categories and links between records) and cite the official text for the law itself.",
        "cite_site_h": "The site as a whole",
        "cite_page_h": "A page",
        "cite_page_p": "Every record page has a \u201cCite this page\u201d box with this filled in.",
        "cite_law_h": "The law itself",
        "cite_law_p": "Laws, decisions and treaties should be cited from their official sources. Each record page links to the source it was read from; official texts are on Justice Laws, the courts' and tribunals' own sites, and Canada's treaty records.",
        "cite_data_h": "The data files",
        "cite_data_p": "The project's own data (summaries, profiles, categories, links) is under CC BY 4.0: credit \u201cCanada's Unfinished Record\u201d and link to the file. Each law keeps its source's terms.",
        "cite_changes": "Pages change when the site is rebuilt, so give the date you read them. Corrections are made in public through the error-report page.",
        "cite_format_site": "Canada's Unfinished Record. {url}. Accessed {accessed}.",
        "cite_format_page": "\u201c{title}.\u201d Canada's Unfinished Record. {url}. Page built {built}. Accessed {accessed}.",
        "cite_format_data": "Canada's Unfinished Record. {file}. {url}. Built {built}. CC BY 4.0.",
        "cite_accessed": "[date you read it]",
        "cite_this": "Cite this page",
        "feed_title": "Updates",
        "feed_intro": "What has changed in the collection, newest first: new records, research profiles, and new versions of laws. The same list is available as an Atom feed for feed readers.",
        "feed_link": "Subscribe with a feed reader (Atom)",
        "feed_new_record": "New record: {title}",
        "feed_profile": "Research profile: {title}",
        "feed_version": "New version of {title}",
    },
    "fr": {
        "records_intro": "Tous les textes que conserve le projet, par ordre alphabétique, répartis sur plusieurs pages. Le filtre cherche dans toutes les pages.",
        "records_pages": "Pages de tous les textes",
        "records_page_of": "Page {i} de {n}, sur {total} textes.",
        "records_filter_all": "Chercher dans tous les textes par titre, numéro, type ou thème",
        "records_more": "Les {n} premiers sont affichés; ajoutez un mot pour réduire la liste.",
        "cite_title": "Comment citer",
        "cite_intro": "Ce site est une collection de recherche, non une publication officielle. Citez-le pour ce qu'il ajoute (résumés, profils, catégories et liens entre les textes) et citez le texte officiel pour la loi elle-même.",
        "cite_site_h": "Le site dans son ensemble",
        "cite_page_h": "Une page",
        "cite_page_p": "Chaque page de texte comporte un encadré \u00ab Citer cette page \u00bb déjà rempli.",
        "cite_law_h": "La loi elle-même",
        "cite_law_p": "Les lois, décisions et traités doivent être cités d'après leurs sources officielles. Chaque page renvoie à la source d'où le texte a été lu; les textes officiels se trouvent sur le site Lois de Justice Canada, les sites des tribunaux et les registres des traités du Canada.",
        "cite_data_h": "Les fichiers de données",
        "cite_data_p": "Les données propres au projet (résumés, profils, catégories, liens) sont sous CC BY 4.0 : mentionnez \u00ab Canada's Unfinished Record \u00bb et donnez le lien vers le fichier. Chaque loi conserve les conditions de sa source.",
        "cite_changes": "Les pages changent quand le site est régénéré : indiquez la date de consultation. Les corrections sont faites publiquement au moyen de la page de signalement d'erreurs.",
        "cite_format_site": "Canada's Unfinished Record. {url}. Consulté le {accessed}.",
        "cite_format_page": "\u00ab {title} \u00bb. Canada's Unfinished Record. {url}. Page générée le {built}. Consulté le {accessed}.",
        "cite_format_data": "Canada's Unfinished Record. {file}. {url}. Généré le {built}. CC BY 4.0.",
        "cite_accessed": "[date de consultation]",
        "cite_this": "Citer cette page",
        "feed_title": "Mises à jour",
        "feed_intro": "Ce qui a changé dans la collection, du plus récent au plus ancien : nouveaux textes, profils de recherche et nouvelles versions de lois. La même liste est offerte en fil Atom pour les lecteurs de fils.",
        "feed_link": "S'abonner avec un lecteur de fils (Atom)",
        "feed_new_record": "Nouveau texte : {title}",
        "feed_profile": "Profil de recherche : {title}",
        "feed_version": "Nouvelle version de {title}",
    },
}.items():
    T[_lang].update(_w)
T["en"]["nav"].update({"cite": "How to cite", "feed": "Updates"})
T["fr"]["nav"].update({"cite": "Comment citer", "feed": "Mises à jour"})
T["en"]["research_desc"].update({"cite": "How to cite the site, a page or the data, and when to cite the official text instead.",
                                 "feed": "New records, profiles and law versions, newest first, with an Atom feed."})
T["fr"]["research_desc"].update({"cite": "Comment citer le site, une page ou les données, et quand citer plutôt le texte officiel.",
                                 "feed": "Nouveaux textes, profils et versions de lois, du plus récent au plus ancien, avec un fil Atom."})
T["en"]["data_files"].update({"records.json": "Every record with its titles, kind, year, categories, citation, summary, cited source, what came after and related records."})
T["fr"]["data_files"].update({"records.json": "Chaque texte avec ses titres, son type, son année, ses catégories, sa référence, son résumé, sa source citée, ce qui a suivi et les textes liés."})
T["fr"]["cited_source_hist"] = "Source citée :"


# Source names on French pages (the register's names are in English).
SOURCE_NAMES_FR = {
    "justice-laws": "Site Web de la législation (Justice)",
    "justice-laws-xml": "Dépôt laws-lois-xml (lois et règlements codifiés)",
    "justice-laws-regulations": "Règlements codifiés (XML)",
    "justice-laws-pit": "XML à jour à une date donnée des lois et règlements codifiés (FTP)",
    "legisinfo": "LEGISinfo",
    "canada-gazette": "Gazette du Canada",
    "lop-historical": "Ressources historiques parlementaires canadiennes",
    "scc-decisions": "Jugements de la CSC",
    "canlii": "CanLII",
    "lac": "Bibliothèque et Archives Canada",
    "open-canada": "Portail du gouvernement ouvert",
    "provincial-portals": "Sites de législation des provinces et territoires",
    "un-treaties": "Instruments des Nations Unies relatifs aux droits de la personne",
    "bailii": "BAILII (décisions du Comité judiciaire du Conseil privé)",
    "canadiana": "Canadiana (publications historiques numérisées, dont les lois annuelles)",
    "ns-legislature": "Législation de la Nouvelle-Écosse",
    "legislation-gov-uk": "legislation.gov.uk",
    "ssfa-curated": "Fiches de textes établies par le projet",
    "canada-treaties": "Section du droit des traités (Recueil des traités du Canada)",
    "justice-charterpedia": "Chartepédia : article 15 (droits à l'égalité)",
    "elections-canada-history": "L'histoire du vote au Canada",
    "pier21": "Histoire de l'immigration : lois canadiennes sur l'immigration (Pier 21)",
    "cirnac-registration": "Contexte de l'inscription au Registre des Indiens (RCAANC)",
    "isc-jordans-principle": "Chronologie : principe de Jordan et services à l'enfance et à la famille des Premières Nations (SAC)",
    "justice-treaties": "Traités internationaux relatifs aux droits de la personne auxquels le Canada est partie",
    "pm-gc": "Communiqués du premier ministre (archivés)",
    "parks-canada": "Répertoire des désignations patrimoniales fédérales (Parcs Canada)",
}


T["en"].update({
    "grounds_heading": "When grounds entered the Canadian Human Rights Act",
    "grounds_intro": "Subsection 3(1) lists the prohibited grounds of discrimination. These are the changes to that list in every version the record holds, read from the text itself. The earliest version held is dated {date}.",
    "grounds_start": "Already in the list in that earliest version: {grounds}.",
    "grounds_added": "Added: “{g}”.",
    "grounds_removed": "Removed: “{g}”.",
    "grounds_reworded": "Reworded: “{old}” became “{new}”.",
    "grounds_see_change": "(see the change)",
    "grounds_act_link": "Read the {title} and its versions",
    "grounds_limit": "Grounds added before the earliest version held are not dated here: the record's versions start where the government's point-in-time copies start.",
})
T["fr"].update({
    "grounds_heading": "Quand les motifs sont entrés dans la Loi canadienne sur les droits de la personne",
    "grounds_intro": "Le paragraphe 3(1) énumère les motifs de distinction illicite. Voici les changements apportés à cette liste dans chaque version que conserve le dossier, lus dans le texte lui-même. La plus ancienne version conservée est datée : {date}.",
    "grounds_start": "Déjà dans la liste dans cette première version : {grounds}.",
    "grounds_added": "Ajouté : « {g} ».",
    "grounds_removed": "Retiré : « {g} ».",
    "grounds_reworded": "Reformulé : « {old} » est devenu « {new} ».",
    "grounds_see_change": "(voir la modification)",
    "grounds_act_link": "Lire la {title} et ses versions",
    "grounds_limit": "Les motifs ajoutés avant la plus ancienne version conservée ne sont pas datés ici : les versions du dossier commencent là où commencent les copies à jour à une date donnée du gouvernement.",
})
