"""Independent, conservative checks applied even when the model approves a pair."""
import re
from catalog import COMMON, exact_name, key_token, lex


_GENERIC_WORDS = COMMON | {key_token(word) for word in '''
    анализ анализатор дополнительные дополнительный optional add additional module modules
    карта карты card cards смарт smart носитель носители dongle usb цифровая подпись token
    консультирование компонент комплектующие plugin плагин библиотека библиотеки продукт продукты
    программа управление сервис workstation interface ос os платформа linux windows macos android ios
    professional edition standard plus base update upgrade обновление редакция набор комплекс
    обновленное расширенный расширенная совместимость производительность облако cloud ключ лицензирование
    новое новости документация offers accessory аксессуар аксессуары software hardware model тип тариф
'''.split()}
_COMMON_PLATFORM = re.compile(r'\b(windows|linux|mac\s*os|android|ios|freebsd)\b', re.I)
_EXPLICIT_PLATFORM = re.compile(r'(?i:\b(?:ос|os)\b|операционн\w*\s+систем\w*)\s*[«"“]?([A-ZА-ЯЁ][\w-]{2,})')
_BOUNDARY = re.compile(r'(?<=[.!?])\s+(?=[«"(]?[A-ZА-ЯЁ0-9])|[;•]\s+|\s+[|]\s+')
_RELATION_CUES = {key: re.compile(pattern, re.I) for key, pattern in {
    'backup': r'резервн|бэкап|backup|восстанов|restor',
    'requires': r'необходим|требуется|required|requires|обязател',
    'renew': r'продлен|продлён|продлить|renew|extension of the licen[cs]e',
    'module': r'модул|расширен|плагин|приложен|библиотек|extension|add.on|plugin',
    'accessory': r'совместим|аксессуар|расходн|compatib|замен|батаре|поддержива|подходит',
    'integration': r'интегр|совместим|поддержива|работ.{0,15}совместно|integrat|compatib|support',
}.items()}


def platforms(text):
    return {match.replace(' ', '').casefold() for match in
            (*_COMMON_PLATFORM.findall(text), *_EXPLICIT_PLATFORM.findall(text))}


def product_identity(label):
    """An identifiable name, product series or part number, beyond category and platform."""
    tokens, platform_names = lex(label), platforms(label)
    names = [token for token in tokens if key_token(token) not in _GENERIC_WORDS and token.casefold() not in platform_names]
    if not names:
        return False
    if len(set(map(key_token, names))) > 1:
        return any(len(token) >= 3 and (token[0].isupper() or any(c.isdigit() for c in token))
                   and not token.isdigit() for token in names)
    token = names[0]
    if len(tokens) > 1 and len(token) >= 3 and any(char.isupper() for char in token[1:]):
        return True
    return len(token) >= 4 and any(char.isalpha() for char in token) and any(char.isdigit() for char in token)


def identity_matches(text, label):
    return product_identity(label) and exact_name(text, label)


def statements(paragraph):
    """Yield evidence from a single source block without joining adjacent items."""
    return (part.strip() for part in _BOUNDARY.split(paragraph) if part.strip())

def negate(text):
    return bool(re.search(r'несовместим|не\s+(?:может\s+)?(?:поддержива|совместим|подходит|предназнач|работает\s+с)|не\s+поставляется\s+для|not\s+(?:compatible|supported|available)|incompatible|does\s+not\s+support',text,re.I))
def versions(text):
    return set(re.findall(r'(?:\bv|верси[ияи]\s+)(\d+(?:\.\d+){0,3})\b',text,re.I))
def version_conflict(anchor,quote):
    left,right=versions(anchor),versions(quote)
    if not left or not right:return False
    # With multiple versions in one excerpt, do not attribute another product's version to the purchase.
    return any(not any(x==y or x.startswith(y+'.') or y.startswith(x+'.') for x in left) for y in right)
def bound_relation(relation, text, anchor_name, target):
    cue = _RELATION_CUES[relation]
    tokens = lex(text)
    keys = [key_token(word) for word in tokens]

    def spans(label):
        name = [key_token(word) for word in lex(label)]
        width = len(name)
        return [(i, i+width) for i in range(len(keys)-width+1) if keys[i:i+width] == name]

    anchors, targets = spans(anchor_name), spans(target)
    if relation == 'renew' and anchors == targets:
        return bool(cue.search(text))
    for a in anchors:
        for b in targets:
            earlier, later = sorted((a, b))
            if not 0 <= later[0]-earlier[1] <= 36:
                continue
            bridge = ' '.join(tokens[earlier[1]:later[0]])
            prefix = ' '.join(tokens[max(0, earlier[0]-6):earlier[0]])
            names_connected = cue.search(bridge) or (cue.search(prefix) and
                              re.fullmatch(r'(?:и|с|для|and|with|for)', bridge, re.I))
            backup_product_support = (relation == 'backup' and earlier == b and
                                      re.search(r'(?:систем|средств|агент|решени)\w*\s+(?:для\s+)?резервн\w+\s+копировани\w*|backup software', prefix, re.I) and
                                      re.search(r'\b(?:поддержива\w+|supports?)\b', bridge, re.I))
            if not (names_connected or backup_product_support):
                continue
            if relation == 'backup' and b[0] > a[0] and not re.search(
                    r'с\s+помощью|посредством|средствами|используя|защища[ею]тся|резервируется|using|backed up (?:by|with)',bridge,re.I):
                continue
            if relation == 'requires' and b[0] < a[0] and not re.search(r'необходим[а-я]* для|требуется для|is required for',bridge,re.I):
                continue
            return True
    return False


def controls(relation,anchor_name,original,target,quote,intent,*,source_block=None):
    if intent!='auto' and relation!=intent:return False
    if negate(source_block or quote) or version_conflict(original,quote):return False
    if relation not in _RELATION_CUES or not _RELATION_CUES[relation].search(quote):return False
    if not identity_matches(quote,anchor_name) or not identity_matches(quote,target):return False
    if len(list(statements(quote))) != 1:return False
    if relation!='renew' and set(map(key_token,lex(target))) <= set(map(key_token,lex(anchor_name))):return False
    return bound_relation(relation, quote, anchor_name, target)


def offer_details(title, paragraphs):
    """Inspect the actual offer's heading and nearby terms, not navigation for other products."""
    start = next((i for i, text in enumerate(paragraphs) if title.strip() == text.strip()), 0)
    selected = []
    for paragraph in paragraphs[start:start+65]:
        if re.match(r'похожие товары|с этим товаром покупают|вам может понравиться|рекомендуем также', paragraph, re.I):
            break
        selected.append(paragraph)
    return selected


_LEGAL = r'юр(?:\.?\s*лиц|идическ\w*\s+лиц)|юридическ\w*\s+лиц|юрлиц|индивидуальн\w*\s+предпринимател|\bип\b'
_PRIVATE = r'физ(?:\.?\s*лиц|ическ\w*\s+лиц)|физлиц|частн\w*\s+(?:лиц|покупател)'
_RESTRICTIVE = r'(?:только|исключительно)\s+(?:(?:для|к продаже|приобрести)\s+)?'
_HARDWARE = re.compile(r'смарт[- ]?карт|аппаратн\w*\s+(?:ключ|носител)|\bтокен\b|smart\s*card|hardware\s+token|картридж|аккумулятор', re.I)


def audience_restriction(segment, title, details):
    wrong = _LEGAL if segment == 'B2C' else _PRIVATE
    own = _PRIVATE if segment == 'B2C' else _LEGAL
    for text in (title, *details):
        if re.search(_RESTRICTIVE + '(?:' + wrong + ')', text, re.I):
            return True
        if re.match(r'тип клиента|конечный пользователь|аудитория', text, re.I):
            if re.search(wrong, text, re.I) and not re.search(own, text, re.I):
                return True
        if segment == 'B2C' and re.search(r'не предназначен\w* для (?:личн|семейн|домашн)', text, re.I):
            return True
    return False


def shop_scope_valid(anchor,segment,title,proof,relation,*,paragraphs=()):
    name=title.casefold().replace('ё','е')
    owned=anchor.casefold().replace('ё','е')
    details = offer_details(title, paragraphs)
    if audience_restriction(segment, title, details):
        return False
    education=r'академич|образовательн|для вузов|для учебн|educational|academic'
    if re.search(education,name) and not re.search(education,owned):
        return False
    if segment=='B2B' and re.search(r'только для физ|для физических лиц|исключительно для дома',name):
        return False
    if segment=='B2C' and re.search(r'для (?:коммерческих|государственных) организаций|только для юр',name):
        return False
    if relation=='module' and _HARDWARE.search(title):
        return False
    bought_platforms = platforms(anchor)
    offered_platforms = platforms(title) or set().union(*(platforms(text) for text in details
        if re.match(r'операционная система|платформа(?:\s|:)', text, re.I)))
    if bought_platforms and offered_platforms and bought_platforms.isdisjoint(offered_platforms):
        return False
    if relation=='backup' and re.search(r'почт|workmail|mailbox',proof,re.I):
        return bool(re.search(r'почт|workmail|mailbox',name))
    return True
