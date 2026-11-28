"""Independent, conservative checks applied even when the model approves a pair."""
import re
from catalog import lex,key_token,exact_name,terms

def negate(text):
    return bool(re.search(r'несовместим|не\s+(?:может\s+)?(?:поддержива|совместим|подходит|предназнач|работает\s+с)|не\s+поставляется\s+для|not\s+(?:compatible|supported|available)|incompatible|does\s+not\s+support',text,re.I))
def versions(text):
    return set(re.findall(r'(?:\bv|верси[ияи]\s+)(\d+(?:\.\d+){0,3})\b',text,re.I))
def version_conflict(anchor,quote):
    left,right=versions(anchor),versions(quote)
    if not left or not right:return False
    # With multiple versions in one excerpt, do not attribute another product's version to the purchase.
    return any(not any(x==y or x.startswith(y+'.') or y.startswith(x+'.') for x in left) for y in right)
def position(text,phrase):
    tokens=[key_token(w) for w in lex(text)]
    target=[key_token(w) for w in lex(phrase)]
    return next((i for i in range(len(tokens)-len(target)+1) if tokens[i:i+len(target)]==target),-1)
def controls(relation,anchor_name,original,target,quote,intent):
    if intent!='auto' and relation!=intent:return False
    if negate(quote) or version_conflict(original,quote):return False
    if not exact_name(quote,target):return False
    # A lone word can be an activity, threat category or publisher. It is not a product identifier.
    # Require a multi-token named entity, or an exact, manufacturer-style alphanumeric part number.
    parts=lex(target)
    is_part_number=len(parts)==1 and len(parts[0])>=6 and bool(re.search('[A-Za-z]',parts[0])) and bool(re.search('[0-9]',parts[0]))
    if len(set(map(key_token,parts)))<2 and not is_part_number:return False
    if relation=='backup':
        a,b=position(quote,anchor_name),position(quote,target)
        if a<0 or b<0:return False
        if b>a and not re.search(r'с\s+помощью|посредством|средствами|используя|защища[ею]тся|резервируется|using|backed up (?:by|with)',quote,re.I):return False
    if relation=='requires':
        a,b=position(quote,anchor_name),position(quote,target)
        if min(a,b)<0:return False
        if b<a and not re.search(r'необходим[а-я]* для|требуется для|is required for',quote,re.I):return False
    return True

def shop_scope_valid(anchor,segment,title,proof,relation):
    name=title.casefold().replace('ё','е')
    owned=anchor.casefold().replace('ё','е')
    education=r'академич|образовательн|для вузов|для учебн|educational|academic'
    if re.search(education,name) and not re.search(education,owned):
        return False
    if segment=='B2B' and re.search(r'только для физ|для физических лиц|исключительно для дома',name):
        return False
    if segment=='B2C' and re.search(r'для (?:коммерческих|государственных) организаций|только для юр',name):
        return False
    if relation=='backup' and re.search(r'почт|workmail|mailbox',proof,re.I):
        return bool(re.search(r'почт|workmail|mailbox',name))
    return True
