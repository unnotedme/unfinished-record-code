"""Interface words in both official languages (ADR-008). Law text and titles come from the records."""

SECTIONS = {
    "acts": {"en": "acts", "fr": "lois"},
    "regulations": {"en": "regulations", "fr": "reglements"},
    "constitution": {"en": "constitution-and-courts", "fr": "constitution-et-tribunaux"},
    "timeline": {"en": "timeline", "fr": "chronologie"},
    "review": {"en": "checking", "fr": "verification"},
    "sources": {"en": "sources", "fr": "sources"},
    "about": {"en": "about", "fr": "a-propos"},
    "report": {"en": "report-an-error", "fr": "signaler-une-erreur"},
}

T = {
    "en": {
        "site": "Still So Far Away",
        "tagline": "Canadian laws on human rights, equality and accessibility, 1867 to today, and how each one changed.",
        "other_lang": "Français", "other_lang_code": "fr",
        "skip": "Skip to main content",
        "nav_label": "Main",
        "nav": {"acts": "Acts", "regulations": "Regulations", "constitution": "Constitution and courts",
                "timeline": "Timeline", "review": "Checking", "sources": "Sources", "about": "About"},
        "home": "Home",
        "preview": "Private preview. Not for publication: this build contains LEGISinfo content, which needs Parliament's permission to republish.",
        "footer_official": "This is not the official version of any law. For legal purposes, use the official publications linked on each page.",
        "footer_ogl": "Contains information licensed under the Open Government Licence – Canada. The Constitution Acts as enacted are from legislation.gov.uk, under the Open Government Licence v3.0.",
        "footer_licence": "Code under Apache-2.0; the project's own text under CC BY 4.0; each law keeps its source's terms.",
        "ruler_label": "Enactments we hold, by year, from 1867 to {today}",
        "ruler_today": "today",
        "home_counts": "{acts} federal Acts and {regs} regulations in English and French, with {versions} dated versions. So far a person has checked {checked} of these records.",
        "files_n": "{n} files",
        "start_here": "Start here",
        "start_acts": "Browse every federal Act in force",
        "start_constitution": "Read the Constitution Acts and the Charter's equality section",
        "start_aca": "See how the Accessible Canada Act has changed",
        "start_timeline": "See when the laws were made",
        "status_heading": "Who has checked this?",
        "status_extracted": "Not yet checked by a person. Software read this record from the source file; it may contain errors.",
        "status_discovered": "A citation only, not yet checked by a person. We do not keep a copy of this source.",
        "status_verified": "Checked by a person on {date}.",
        "status_short": {"extracted": "Not yet checked", "discovered": "Citation only", "human_verified": "Checked",
                         "ai_classified": "Not yet checked", "rejected": "Rejected", "needs_correction": "Needs correction"},
        "status_more": "What checking means",
        "official": "Official version",
        "read_text": "Read the text",
        "sections_n": "{n} sections",
        "text_heading": "Text",
        "text_unofficial": "Unofficial reproduction, current to {date}. Read the official version at",
        "text_unofficial_nodate": "Unofficial reproduction. Read the official version at",
        "contents": "Contents",
        "facts": "Details",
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
        "sources_heading": "Where this record comes from",
        "retrieved": "retrieved {date}",
        "fallback": "Available in English only.",
        "acts_title": "Federal Acts", "acts_intro": "Every consolidated federal Act Justice Canada publishes, in its current form.",
        "regs_title": "Federal regulations", "regs_intro": "Regulations are made under an Act and often hold its details: who must report, who qualifies, what is paid.",
        "constitution_title": "Constitution and courts",
        "constitution_intro": "The Constitution Acts as the UK Parliament enacted them, the Charter's equality section, and court decisions we cite.",
        "filter": "Filter by title or number", "filter_count": "{n} shown",
        "col_title": "Title", "col_chapter": "Chapter", "col_enacted": "Enacted", "col_versions": "Versions",
        "col_status": "Checked", "col_number": "Number", "col_act": "Made under", "col_type": "Kind", "col_date": "Date",
        "types": {"act": "Act", "regulation": "Regulation", "constitutional_provision": "Constitution",
                  "constitutional_amendment": "Constitutional amendment", "court_decision": "Court decision",
                  "international_convention": "International convention"},
        "timeline_title": "When the laws were made",
        "timeline_intro": "Federal Acts in force today, by the decade in which each was enacted. Acts that have been repealed are not in this collection yet, so earlier decades look emptier than they were.",
        "timeline_missing": "{n} Acts give no year in their files, for example the Access to Information Act, and are not counted.",
        "see_figures": "See the figures by decade",
        "decade": "Decade", "acts_count": "Acts",
        "chart_table": "The same figures as a table",
        "review_title": "Checking", "review_intro": "Software reads records from their sources. Only a registered reviewer can mark one as checked, after comparing it with the source. Reviewers' notes and interpretations are not published yet.",
        "review_counts": "Records by kind and status",
        "review_queue": "Research subjects and their status",
        "queue_status": {"open": "Ready for review", "needs_source": "Waiting for a source", "deferred": "Set aside for now",
                         "done": "Checked"},
        "priority": "Priority", "subject": "Subject", "record": "Record",
        "sources_title": "Sources and their terms",
        "sources_intro": "Every record names its source. These are the sources this site republishes from, and what their terms allow.",
        "not_shown": "Not shown on this site: Parliament's LEGISinfo bill records, until Parliament grants permission to republish them.",
        "licence": "Terms", "institution": "Publisher",
        "about_title": "About this site",
        "notes": "Record notes",
        "cited_source": "Read the decision at",
        "not_found": "Page not found", "not_found_body": "There is no page at this address. Start from the home page.",
        "lang_name": {"en": "English", "fr": "French"},
        "report_title": "Report an error",
        "report_this": "Report an error on this page",
        "report_link": "Report an error",
    },
    "fr": {
        "site": "Still So Far Away",
        "tagline": "Les lois canadiennes sur les droits de la personne, l'égalité et l'accessibilité, de 1867 à aujourd'hui, et leur évolution.",
        "other_lang": "English", "other_lang_code": "en",
        "skip": "Passer au contenu principal",
        "nav_label": "Principal",
        "nav": {"acts": "Lois", "regulations": "Règlements", "constitution": "Constitution et tribunaux",
                "timeline": "Chronologie", "review": "Vérification", "sources": "Sources", "about": "À propos"},
        "home": "Accueil",
        "preview": "Aperçu privé. Ne pas publier : cette version contient des données de LEGISinfo, dont la reproduction exige la permission du Parlement.",
        "footer_official": "Ceci n'est la version officielle d'aucune loi. À des fins juridiques, consultez les publications officielles indiquées sur chaque page.",
        "footer_ogl": "Contient des informations visées par la Licence du gouvernement ouvert – Canada. Les lois constitutionnelles dans leur version édictée proviennent de legislation.gov.uk, sous la Open Government Licence v3.0.",
        "footer_licence": "Code sous licence Apache-2.0; textes du projet sous CC BY 4.0; chaque loi conserve les conditions de sa source.",
        "ruler_label": "Textes édictés que nous conservons, par année, de 1867 à {today}",
        "ruler_today": "aujourd'hui",
        "home_counts": "{acts} lois fédérales et {regs} règlements en français et en anglais, avec {versions} versions datées. Jusqu'ici, une personne a vérifié {checked} de ces documents.",
        "files_n": "{n} fichiers",
        "start_here": "Pour commencer",
        "start_acts": "Parcourir toutes les lois fédérales en vigueur",
        "start_constitution": "Lire les lois constitutionnelles et l'article de la Charte sur l'égalité",
        "start_aca": "Voir l'évolution de la Loi canadienne sur l'accessibilité",
        "start_timeline": "Voir quand les lois ont été adoptées",
        "status_heading": "Qui a vérifié ce document?",
        "status_extracted": "Pas encore vérifié par une personne. Un logiciel a lu ce document dans le fichier source; il peut contenir des erreurs.",
        "status_discovered": "Simple référence, pas encore vérifiée par une personne. Nous ne conservons pas de copie de cette source.",
        "status_verified": "Vérifié par une personne le {date}.",
        "status_short": {"extracted": "Pas encore vérifié", "discovered": "Référence seulement", "human_verified": "Vérifié",
                         "ai_classified": "Pas encore vérifié", "rejected": "Rejeté", "needs_correction": "À corriger"},
        "status_more": "Ce que signifie la vérification",
        "official": "Version officielle",
        "read_text": "Lire le texte",
        "sections_n": "{n} articles",
        "text_heading": "Texte",
        "text_unofficial": "Reproduction non officielle, à jour au {date}. Lisez la version officielle sur",
        "text_unofficial_nodate": "Reproduction non officielle. Lisez la version officielle sur",
        "contents": "Table des matières",
        "facts": "Détails",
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
        "sources_heading": "Provenance de ce document",
        "retrieved": "consulté le {date}",
        "fallback": "Disponible en anglais seulement.",
        "acts_title": "Lois fédérales", "acts_intro": "Toutes les lois fédérales codifiées publiées par Justice Canada, dans leur forme actuelle.",
        "regs_title": "Règlements fédéraux", "regs_intro": "Les règlements sont pris en vertu d'une loi et en précisent souvent les détails : qui doit rendre compte, qui est admissible, ce qui est versé.",
        "constitution_title": "Constitution et tribunaux",
        "constitution_intro": "Les lois constitutionnelles telles qu'édictées par le Parlement du Royaume-Uni, l'article de la Charte sur l'égalité et les décisions judiciaires citées.",
        "filter": "Filtrer par titre ou numéro", "filter_count": "{n} affichés",
        "col_title": "Titre", "col_chapter": "Chapitre", "col_enacted": "Édictée", "col_versions": "Versions",
        "col_status": "Vérifié", "col_number": "Numéro", "col_act": "Pris en vertu de", "col_type": "Type", "col_date": "Date",
        "types": {"act": "Loi", "regulation": "Règlement", "constitutional_provision": "Constitution",
                  "constitutional_amendment": "Modification constitutionnelle", "court_decision": "Décision judiciaire",
                  "international_convention": "Convention internationale"},
        "timeline_title": "Quand les lois ont été adoptées",
        "timeline_intro": "Les lois fédérales en vigueur aujourd'hui, selon la décennie de leur adoption. Les lois abrogées ne figurent pas encore dans la collection : les décennies anciennes paraissent donc moins remplies qu'elles ne l'étaient.",
        "timeline_missing": "{n} lois n'indiquent aucune année dans leurs fichiers, par exemple la Loi sur l'accès à l'information, et ne sont pas comptées.",
        "see_figures": "Voir les données par décennie",
        "decade": "Décennie", "acts_count": "Lois",
        "chart_table": "Les mêmes données sous forme de tableau",
        "review_title": "Vérification", "review_intro": "Un logiciel lit les documents dans leurs sources. Seule une personne inscrite comme réviseure peut marquer un document comme vérifié, après l'avoir comparé à la source. Les notes et interprétations des réviseurs ne sont pas encore publiées.",
        "review_counts": "Documents par type et par statut",
        "review_queue": "Sujets de recherche et leur statut",
        "queue_status": {"open": "Prêt à vérifier", "needs_source": "En attente d'une source", "deferred": "Mis de côté pour l'instant",
                         "done": "Vérifié"},
        "priority": "Priorité", "subject": "Sujet", "record": "Document",
        "sources_title": "Sources et conditions",
        "sources_intro": "Chaque document indique sa source. Voici les sources reproduites sur ce site et ce que leurs conditions permettent.",
        "not_shown": "Absent de ce site : les fiches de projets de loi LEGISinfo du Parlement, tant que le Parlement n'en a pas permis la reproduction.",
        "licence": "Conditions", "institution": "Éditeur",
        "about_title": "À propos de ce site",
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
<p>Still So Far Away gathers Canadian laws on human rights, equality, diversity, inclusion and accessibility from 1867 to today, with every version of each text and where it came from. It is an open research project.</p>
<h2 id="status">What checking means</h2>
<p>Software collects each record from its source and reads its title, dates and text. That is all most records have had so far. A record is <strong>checked</strong> only after a registered reviewer compares it with its source and records the result. Software never marks a record as checked, and no artificial intelligence output is treated as fact.</p>
<p>Each page says which of these applies.</p>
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
<p>Still So Far Away rassemble les lois canadiennes sur les droits de la personne, l'égalité, la diversité, l'inclusion et l'accessibilité, de 1867 à aujourd'hui, avec chaque version de chaque texte et sa provenance. C'est un projet de recherche ouvert.</p>
<h2 id="status">Ce que signifie la vérification</h2>
<p>Un logiciel recueille chaque document dans sa source et en lit le titre, les dates et le texte. C'est tout ce que la plupart des documents ont reçu jusqu'ici. Un document n'est <strong>vérifié</strong> qu'après qu'une personne inscrite comme réviseure l'a comparé à sa source et a consigné le résultat. Aucun logiciel ne marque un document comme vérifié, et aucun résultat d'intelligence artificielle n'est traité comme un fait.</p>
<p>Chaque page indique ce qui s'applique.</p>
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
