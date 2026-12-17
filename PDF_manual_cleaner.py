import pdfplumber
import glob
import os
import re

def decode_shifted_font(text):
    """
    Restaure mathématiquement le texte français corrompu par un décalage ASCII -29,
    tout en protégeant les balises (cid:) et les mots étrangers valides.
    """
    if "(cid:" not in text:
        return text
        
    if not re.search(r'/H\(cid:\d+\)|GH\(cid:\d+\)|/HV\(cid:\d+\)|OHV\(cid:\d+\)', text):
        return text 

    def shift_char(c):
        if c in [' ', '\n', '\t', '\r']: return c
        custom = {
            'p': 'é', 'q': 'è', 'r': 'ê', 'j': 'à', 'o': 'ç', 'k': 'â',
            'v': 'î', '¶': '"', 'µ': '"', '>': '[', '<': ']', '@': ']', 
            '\\': 'y', '/': 'L'
        }
        if c in custom: return custom[c]
        try: return chr(ord(c) + 29)
        except ValueError: return c

    def decode_cid(cid_str):
        try:
            cid_val = int(cid_str)
            cid_map = {3: ' ', 17: '.', 10: "'", 11: '(', 12: ')', 29: ':', 16: '-', 14: '+', 15: ','}
            if cid_val in cid_map: return cid_map[cid_val]
            return chr(cid_val + 29)
        except ValueError: return ""

    result_lines = []
    token_pattern = r"(\(cid:\d+\))|(?<![A-Za-z])([A-Z]?[a-zà-ÿ]+(?:[-'][a-zà-ÿ]+)*)(?![A-Za-z])"
    
    for line in text.splitlines():
        if "(cid:" not in line:
            result_lines.append(line)
            continue
            
        parts = re.split(token_pattern, line)
        line_result = ""
        for part in parts:
            if not part: continue
            
            if part.startswith("(cid:"):
                cid_num = part[5:-1]
                line_result += decode_cid(cid_num)
            elif re.match(r"^[A-Z]?[a-zà-ÿ]+(?:[-'][a-zà-ÿ]+)*$", part):
                if part in ['j', 'p', 'q', 'r', 'o', 'k', 'v']:
                    line_result += shift_char(part)
                else:
                    line_result += part
            else:
                line_result += "".join(shift_char(c) for c in part)
        
        result_lines.append(line_result)
        
    return "\n".join(result_lines)


import re

def clean_phonetic_gibberish(text):
    """
    Cleans broken custom fonts, emojis, phonetic gibberish,
    and reconnects sentences broken by PDF formatting.
    """
    # 1. Base decoding (assuming this function is defined elsewhere in your script)
    text = decode_shifted_font(text)
    
    # 2. Clean PDF CID artifacts
    text = text.replace("(cid:15)(cid:3)", ", ")
    text = text.replace("(cid:15)", ",")
    text = text.replace("(cid:3)", " ")
    text = text.replace("(cid:22)", "")

    # 3. Global Emojis & Strange Characters Replacements
    replacements = {
        "✂": "ʒ", "✄": "ʃ", "☎": "ə",
        "✆": "p", "✝": "r", "✟": "o", "✠": "n", "✡": "c", "☛": "é",
        "☞": "š", "✌": "ž", "✍": "dž",
        "é est prononcé tch": "č est prononcé tch",
        "[c]": "[ʁ]", "[o]": "[ɾ]", "[n]": "[ʀ]",
        "[ə] (fuite)": "[ɥ] (fuite)",
        "œ": "œ", "ø": "ø"
    }
    for bad_char, good_char in replacements.items():
        text = text.replace(bad_char, good_char)

    text = re.sub(r'✆\s*✝\s*✟\s*✠\s*✟\s*✠\s*✡\s*☛', 'prononcé', text)

    # 4. Armenian Bracket Fix (reconnects brackets broken by superscripts)
    text = re.sub(r'\[\s*([^\]]+?)\s*\]', lambda m: '[' + re.sub(r'\s+', '', m.group(1)) + ']', text)

    # 5. INTRA-BRACKET TRANSLATOR (The smart phonetic engine)
    def fix_inside_brackets(match):
        content = match.group(1)
        
        # Nasal vowels (tilde shifted to curly brace)
        content = content.replace("-{", "ɛ̃")
        content = content.replace("${", "ɑ̃")
        content = content.replace("'{", "ɔ̃")
        content = content.replace("œ{", "œ̃")
        
        # Ligatures & Armenian specifics
        content = content.replace("oe", "œ") 
        content = content.replace("Š", "ə")
        
        # THE OCCITAN SHIELD: 
        # Only translate 'ɾ', '-', and 'S' if we are NOT in the Occitan PDF.
        if "occitan" not in text.lower():
            content = content.replace("ɾ", "o")
            content = content.replace("-", "ɛ")
            content = content.replace("S", "ʁ")
            
        return f"[{content}]"

    # Apply the Intra-Bracket Translator to anything inside [...]
    text = re.sub(r'\[([^\]\)]+)\]', fix_inside_brackets, text)  

    # 6. Specific Regex Fixes
    text = re.sub(r'\[\s*✂\s*\]', '[ʒ]', text)
    text = re.sub(r'\[\s*✄\s*\]', '[ʃ]', text)
    text = re.sub(r'\[\s*☎\s*\]', '[ə]', text)
    text = re.sub(r'\[\s*✞\s*ʃ\s*\]', '[ɑ̃]', text)
    text = re.sub(r'\[\s*\(cid:0\)\s*ʃ\s*\]', '[ɔ̃]', text)
    text = re.sub(r'\[\s*✁\s*ʃ\s*\]', '[ɛ̃]', text)
    text = re.sub(r'\[\s*p\s*p\s*\]', '[pʰ]', text)
    text = re.sub(r'\[\s*t\s*p\s*\]', '[tʰ]', text)
    text = re.sub(r'\[\s*k\s*p\s*\]', '[kʰ]', text)
    text = re.sub(r'\[\s*t\s*rp\s*\]', '[tʃʰ]', text)
    
    # Khmer [7] isolation fix
    text = re.sub(r'\[\s*7\s*\]', '[ɥ]', text)
    text = re.sub(r'\[([^\]\)]*?)7([^\]\)]*?)[\]\)]', r'[\1ɥ\2]', text)

    # Tagalog "chou" invisible corruption fix
    text = re.sub(r'chou prononcé \[[^\]]*u\]\]?', 'chou prononcé [tʃu]', text)
    
    # Pashto consonant explosion fix
    text = re.sub(
        r'Z,\s*\),\s*N,\s*J,\s*T,.*?Z,\s*\\', 
        'ʈ, ɖ, k, g, q, ts, dz, tʃ, dʒ, f, s, z, ʂ, ʐ, ʃ, ʒ, x, ɣ, h, m, n, ɳ, l, r, ɽ, j, w', 
        text, flags=re.DOTALL
    )

   # 7. Language-Specific Dictionaries (Surgical strike replacements)
    language_fixes = {
        # --- SHARED / COMMON PDF BUGS (Fixes multiple languages at once) ---
        "[o]/[']": "[o]/[ɔ]",
        "[o,']": "[o,ɔ]",
        "€": "ʰ",
        "[d] (jardin)": "[ʒ] (jardin)",
        "[d] (joue)": "[ʒ] (joue)",
        ">°@ °XI": "[œ] œuf",
        ">°@": "[œ]",

        # --- ANGLAIS ---
        "[t<k,læk,pu:l,de<]": "[tɪk,læk,pu:l,deɪ]",
        "[lə'fe<]": "[lə'feɪ]",
        "[læ{nd]": "[læ̃nd]",
        "[pæ{:n]": "[pæ̃:n]",
        "['mæ:r<ə'd':rz'tU%kl<t]": "['mæ:rɪə'dɔ:rz'tʃɒklɪt]",
        "[maʁiad'ʁləU'k''la]": "[maʁiadɔʁləʃɔkɔla]",
        "[lə'U'k'la]": "[lə'ʃɔkɔla]",
        "[p'ʁ]": "[pɔʁ]",
        "[p'ʁt]": "[pɔʁt]",
        "[p'ʁtik]": "[pɔʁtik]",
        "[D]": "[ɲ]",
        "[sɛD]": "[sɛɲ]",
        "[pe<]": "[peɪ]",
        "[fu<]": "[fuɪ]", 
        "[sɥœS]": "[sɥœʁ]",

        # --- CATALAN ---
        "/i, e, -, a, ', o, u/": "/i, e, ɛ, a, ɔ, o, u/",
        "[ʁ'p]": "[ʁɔp]",
        "[ʁuU]": "[ʁuʃ]",

        # --- GREC MODERNE ---
        "[a, 0, i, ', u]": "[a, ɛ, i, ɔ, u]",
        "[m0'sj0l0d0pi't0]": "[mɛ'sjɛlɛdɛpi'tɛ]",
        "['xap0nilg]": "['xapɛniŋg]",
        "[apnil]": "[apniŋ]",
        "[0]": "[ɛ]",
        "francdais": "français",

        # --- SPANISH ---
        "[a,$]": "[a,ɑ]",
        "[e,ɛ] vs. [ɛ̃]": "[e,ɛ] vs. [ɛ̃]",
        "[ɛ̃] (père)": "[ɛ] (père)",
        "[b/ʒ/g]": "[b/d/g]",
        "[d], [ʃ] et [j]": "[ʒ], [ʃ] et [j]",
        "bouge/bouche/bouille": "bouge/bouche/bouille",

        # --- GEORGIEN ---
        "[p,t,k>p',t',k']": "[p, t, k] > [p', t', k']",
        "[oe] peur": "[œ] peur",
        "[ø]/[oe]": "[ø]/[œ]",

        # --- FILIPINO / TAGALOG ---
        "[J]": "[ɛ]",
        "[¾]": "[ø]",
        "[Í]": "[œ]",
        "an [m]": "an [ɑ̃]",
        "la fricative [r]": "la fricative [ʃ]",
        "l'affriquée [y]": "l'affriquée [tʃ]",
        "[p] uvulaire": "[ʁ] uvulaire",
        "assisI assezI serre": "assis / assez / serre",
        "pasLpaon X potLpont X paix Lpain": "pas/paon, pot/pont, paix/pain",
        "pasLpaon X potLpont X paix\nLpain": "pas/paon, pot/pont, paix/pain",
        "PilipinasK": "Pilipinas.",
        "oœ": "où",
        "spécifique Ï en": "spécifique : en",

        # --- HINDI & URDU ---
        "bEl 'cheveu'": "[ba:l] 'cheveu'",
        "k] 'de'": "[ki:] 'de'",
        "zn ’laine’": "[u:n] ’laine’",
        "zn 'laine'": "[u:n] 'laine'",
        "[tK, dK]": "[ʈ, ɖ]",
        "uvulaire S du français": "uvulaire [ʁ] du français",
        "consonnes [v] et [p€]": "consonnes [dʒ] et [pʰ]",
        "pose [pov]": "pose [podʒ]",
        "fait [p€-]": "fait [pʰɛ]",
        "(larKk], (cid:30)Ed])": "([laɽki:], [a:di:])",

        # --- KRIOL / MANJAKU / NEPALI ---
        "/e/ et /-/": "/e/ et /ɛ/",
        "/o/ et /'/": "/o/ et /ɔ/",
        "/b'{l/": "/bɔ̃ŋ/",
        "/Š/": "/ə/",
        "/-/": "/ɛ/",
        "/'/": "/ɔ/",
        "/a(cid:157)/": "/aː/",
        "/i/, /u/, /e/, /o/, /^/, /a/, /[/, /x/, /z/, /^/{ , et /ã/": "/i/, /u/, /e/, /o/, /ʌ/, /a/, /ĩ/, /ũ/, /ẽ/, /ʌ̃/, et /ã/",
        "/U/": "/ʃ/",
        "/d/": "/ʒ/",
        "/S/": "/ʁ/",
        "à la place de [d],": "à la place de [ʒ],",
        "[Ua]": "[ʃa]",

        # --- KURDE (SORANI) ---
        "plut˜t du c˜Wp": "plutôt du côté",
        "[a] en finale de syllabe (vigneI peigneI grogne)": "[ɲ] en finale de syllabe (vigne, peigne, grogne)",
        "bancLbonLbain": "banc/bon/bain",
        "pèreLpeur": "père/peur",
        "peurLpeu": "peur/peu",
        "féeLfeu": "fée/feu",
        "ElitLluLloup)": "(lit/lu/loup)",
        "EbouéeLbuée)": "(bouée/buée)",
        "[J]/[Í]/": "[ɛ]/[œ]/",
        "[Í]/[¾]": "[œ]/[ø]",
        "[e]/[¾]": "[e]/[ø]",
        "[T]": "[ɥ]",

        # --- PASHTO ---
        "DjalElEbEd": "Djalâlâbâd",
        "[$]": "[ɑ]",
        "[Š{]": "[ə̃]",
        "[Y]": "[ɣ]",
        "[Ä]": "[ɣ]",
        "[Äwa]": "[ɣwa]",

        # --- PERSIAN ---
        "[A]": "[ɑ]",
        "[ʀ]": "[n]",
        "[b] (vigneI peigne)": "[ɲ] (vigne, peigne)",
        "[b]\n(vigneI peigne)": "[ɲ] (vigne, peigne)",
        "[m] fricatif": "[ʁ] fricatif",
        "esportI estratégie": "esport, estratégie",
        "l\"": "l'",

        # --- PEUL ---
        "[v], [z], [ʃ], [d] et [ʁ]": "[v], [z], [ʃ], [ʒ] et [ʁ]",
        "[s'ma:s]": "[sɔma:s]",
        "la glottale [f]": "la glottale [ʔ]",
        "[fisin]": "[ʔisin]",
        "[feta:s]": "[ʔeta:s]",

        # --- POLISH ---
        "mon [ʀ] ami": "mon [n] ami",

        # --- REUNIONNAIS ---
        "([y], [ø], [œ] sont": "([y], [ø], [œ]) sont", 
        "d'arbre), Les paires": "d'arbre). Les paires",

        # --- NEPALI --- (pdfplumber loses all spaces in this passage due to font encoding)
        "/i/, /u/, /e/, /o/, /^/, /a/, /[/,/x/,/z/,/^/{,et/ã/": "/i/, /u/, /e/, /o/, /ʌ/, /a/, /ĩ/, /ũ/, /ẽ/, /ʌ̃/, et /ã/",

        # --- [U] SYMBOL -> [ʃ] (affects Espagnol, Grec, Hindi, Ourdou, Italien) ---
        # In these PDFs, the ʃ (voiceless palato-alveolar fricative) is encoded as U
        "[U] (chou)": "[ʃ] (chou)",
        "[U] scienza": "[ʃ] scienza",
        "['Uɛntsa]": "['ʃɛntsa]",
        "['U-ntsa]": "['ʃɛntsa]",
        "[U] chien": "[ʃ] chien",
        "[Ujɛ̃]": "[ʃjɛ̃]",
        "[Uj-{]": "[ʃjɛ̃]",
        "les fricatives palatales-alvéolaires [U]": "les fricatives palatales-alvéolaires [ʃ]",
        "la sourde correspondante [U]": "la sourde correspondante [ʃ]",
        "les trois consonnes [d], [U] et [j]": "les trois consonnes [ʒ], [ʃ] et [j]",

        # --- ITALIEN TABLE ---
        "[v] giraffa [vi'raffa]": "[dʒ] giraffa [dʒi'raffa]",
        "[d] girafe [diʁaf]": "[ʒ] girafe [ʒiʁaf]",
        "[diSaf]": "[diʁaf]",
        "[nøSolodi]": "[nøʁolodi]",
        "[katS]": "[katʁ]",
        "cielo ['y-lo]": "cielo ['yɛlo]",
        "ciel [sj-l]": "ciel [sjɛl]",
        "j'ai [d-], [de]": "j'ai [dɛ], [de]",
        "[newrolo'via]": "[newroloˈdʒia]",
        "[-(cid:21)]": "[ɛ̃]",

        # --- BULGARE ---
        "(cid:10)": "Н",
        "le a réduit [] hors accent": "le a réduit [ə] hors accent",
        "le l alvéolaire [á] devant": "le l alvéolaire [ɫ] devant",

        # --- BENGALI / OURDOU / HINDI ---
        # Note: pdfplumber extracts this as [t,KdK] (comma before K), not [tK,dK]
        "[t,KdK]": "[ʈ,ɖ]",
        "[tK,dK]": "[ʈ,ɖ]",

        # --- NEPALI run-on (pdfplumber strips all spaces from this entire passage) ---
        "/ã/.Lesnépalophonesontsouventdesdifficultésàdistinguerenfrançais/e/et/ɛ/(féevs.fais),/o/et/ɔ/(vôtrevs.votre),ouencore/œ/et/ɔ/(peurvs.port).Laprononciationdesvoyellesfrançaisesétantarticuléeavecplusdetensionmusculaire,lesnépalophonesn\u2019arriventsouventpasbienàproduirelabonnedistinctionentre":
            "/ã/. Les népalphones ont souvent des difficultés à distinguer en français /e/ et /ɛ/ (fée vs. fais), /o/ et /ɔ/ (vôtre vs. votre), ou encore /œ/ et /ɔ/ (peur vs. port). La prononciation des voyelles françaises étant articulée avec plus de tension musculaire, les népalphones n\u2019arrivent souvent pas bien à produire la bonne distinction entre",
    }
    
    # Upgrade the dictionary loop to be immune to PDF line breaks and weird spacing
    for bad_str, good_str in language_fixes.items():
        # 1. Escape special characters (like [, ], (, )) so they don't break the regex
        regex_pattern = re.escape(bad_str)
        
        # 2. Convert all literal escaped spaces into '\s+' (matches any space, tab, or newline)
        regex_pattern = regex_pattern.replace(r'\ ', r'\s+')
        
        # 3. Catch explicit '\n' if you accidentally left any in your dictionary
        regex_pattern = regex_pattern.replace(r'\n', r'\s+')
        
        # 4. Perform the replacement using the flexible regex
        # (Using a lambda protects the replacement string if it contains special characters)
        text = re.sub(regex_pattern, lambda m, repl=good_str: repl, text)

    # 8. SMART SPACING CLEANUP
    # Fix words split by hyphens at the end of a line (e.g., phono-\nlogie)
    text = re.sub(r'(\w+)-\n\s*(\w+)', r'\1\2', text)
    
    # If a line break is followed by a lowercase letter, it's a broken sentence: reconnect it!
    # EXCEPTION: don't reconnect if the previous line ends mid-word (no space before newline),
    # as that indicates a spacing-loss encoding issue, not a true line break.
    text = re.sub(r'(?<= )\n\s*([a-zà-ÿœø])', r' \1', text)
    
    # Remove useless spaces at the end of a line
    text = re.sub(r' +\n', '\n', text)
    
    # Clean up double spaces accidentally left behind (without destroying table structures)
    text = re.sub(r' {2,}', ' ', text)
        
    return text


def format_pretty_table(table):
    """Formate une liste de listes en un tableau Markdown parfaitement aligné."""
    if not table:
        return ""
        
    max_cols = max(len(row) for row in table)
    normalized_table = [row + [""] * (max_cols - len(row)) for row in table]
    col_widths = [max(len(str(item)) for item in col) for col in zip(*normalized_table)]
    
    formatted_lines = []
    for i, row in enumerate(normalized_table):
        padded_row = [str(item).ljust(width) for item, width in zip(row, col_widths)]
        formatted_lines.append("| " + " | ".join(padded_row) + " |")
        
        if i == 0:
            divider = ["-" * width for width in col_widths]
            formatted_lines.append("|-" + "-|-".join(divider) + "-|")
            
    return "\n".join(formatted_lines)


def extract_phonology_with_plumber(file_path):
    # CORRECTION : Ancrages supprimés. Accents sur "É/E" rendus totalement flexibles.
    # L'expression cherchera le titre n'importe où dans la ligne, ce qui contourne les espaces invisibles.
    start_pattern = re.compile(r"(?:(?:[IVX]+|\d+|[A-Z])[\.\-]?\s*)?(?:(?:É|E|È)L(?:É|E|È)MENTS?\s+DE\s+)?(?:PHONOLOGIE|MORPHO-?PHONOLOGIE|MORPHONOLOGIE|PHONÉTIQUE)(?:\s+ET\s+LEXIQUE)?", re.IGNORECASE)
    end_pattern = re.compile(r"(?:(?:[IVX]+|\d+|[A-Z])[\.\-]?\s*)?(?:(?:É|E|È)L(?:É|E|È)MENTS?\s+DE\s+)?(?:GRAMMAIRE|MORPHOSYNTAXE|LEXIQUE\s+ET\s+GRAMMAIRE|DOMAINE\s+NOMINAL|VERBE\s+ET\s+PHRASE|MORPHOLOGIE)", re.IGNORECASE)
    
    is_extracting = False
    extracted_content = []
    
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_height = page.height
            page_width = page.width
            crop_top = 0
            crop_bottom = page_height
            
            found_start_on_page = False
            found_end_on_page = False
            
            lines_data = page.extract_text_lines()
            for line_dict in lines_data:
                # Retrait des espaces insécables qui font échouer l'extracteur
                text_content = line_dict["text"].replace("\xa0", " ").strip()
                
                if not is_extracting:
                    match = start_pattern.search(text_content)
                    if match and match.start() <= 20 and len(text_content) < 120:
                        
                        # --- NOUVEAU BOUCLIER ANTI-FAUX POSITIFS ---
                        match_text = match.group(0).lower()
                        if "lément" not in match_text and "lement" not in match_text and len(text_content) > 60:
                            continue
                        # -------------------------------------------
                        
                        is_extracting = True
                        found_start_on_page = True
                        crop_top = line_dict["top"]
                
                        
                elif is_extracting:
                    match = end_pattern.search(text_content)
                    if match and match.start() <= 20 and len(text_content) < 120:
                        found_end_on_page = True
                        # If GRAMMAIRE starts at the very top of this page (top < 100),
                        # it means the phonology section ended on the previous page entirely.
                        # Set crop_bottom to crop_top so nothing from this page is included.
                        if line_dict["top"] < 100 and not found_start_on_page:
                            crop_bottom = crop_top  # exclude this page entirely
                        else:
                            crop_bottom = line_dict["top"] - 1  # -1 excludes the section header line itself
                        is_extracting = False  # FIX: reset so we don't bleed into next page
                        break
            
            if not is_extracting and not found_start_on_page:
                continue
                
            if crop_bottom <= crop_top:
                crop_bottom = crop_top + 1
                
            bounding_box = (0, crop_top, page_width, crop_bottom)
            cropped_page = page.within_bbox(bounding_box)
            
            text = cropped_page.extract_text()
            if text:
                # 1. On nettoie le texte AVANT d'ajouter les tableaux
                cleaned_text = clean_phonetic_gibberish(text)
                extracted_content.append(cleaned_text)
            
            tables = cropped_page.extract_tables()
            if tables:
                extracted_content.append("\n\n--- EXTRACTED DATA TABLES ---")
                for table in tables:
                    cleaned_table = []
                    for row in table:
                        clean_row = [str(cell).replace('\n', ' ').strip() if cell is not None else "" for cell in row]
                        if any(clean_row):
                            cleaned_table.append(clean_row)
                    
                    if cleaned_table:
                        # 2. On ajoute les tableaux après, pour que leurs espaces soient préservés
                        pretty_table = format_pretty_table(cleaned_table)
                        extracted_content.append(pretty_table)
                        extracted_content.append("")
                        
                extracted_content.append("-----------------------------\n")
                
            if found_end_on_page:
                break

    return "\n".join(extracted_content)


# --- MAIN EXECUTION BLOCK ---

input_folder_path = r"C:\Users\catch\Documents\M1s2 IDL\Gestion_project\mvp2_pdfs\*"
output_file_path = r"C:\Users\catch\Documents\M1s2 IDL\Gestion_project\extracted_phonology_data_mvp2.txt"

with open(output_file_path, "w", encoding="utf-8") as output_file:
    for pdf in glob.glob(input_folder_path):
        file_name = os.path.basename(pdf)
        print(f"Processing {file_name}...") 
        
        final_content = extract_phonology_with_plumber(pdf)
        
        output_file.write(f"========== Results for {file_name} ==========\n")
        if final_content.strip():
            output_file.write(final_content + "\n\n\n")
        else:
            output_file.write("No phonology/morphonology section found.\n\n\n")

print(f"\nSuccess! All extractions have been beautifully cleaned and saved to:\n{output_file_path}")