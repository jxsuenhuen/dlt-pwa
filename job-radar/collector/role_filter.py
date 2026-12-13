"""Strict niche-employer and business operations role policy."""
import re
EXCLUDE=re.compile(r"外贸|经理|主管|总监|负责人|外销|财务|会计|成本|预算|审计|税务|技术|研发|工程|制造|生产|工艺|设备|质量|质检|市场营销|人事|招聘|软件开发|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade|cost|controller|controlling|finance|financial|accountant|accounting|audit|tax|technology|technical|engineering|engineer|manufacturing|production|quality|marketing|recruiter|software|developer)\b",re.I)
DIRECT=re.compile(r"订单|跟单|SAP|ERP|\border\b",re.I)
SUPPORT=re.compile(r"助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative)\b",re.I)
DOMAIN=re.compile(r"商务|销售支持|销售助理|客户服务|采购|运营|commercial|customer service|customer care|sales support|sales assistant|inside sales|purchasing|procurement|operations|sales administration",re.I)
EVIDENCE=re.compile(r"订单录入|订单处理|订单管理|订单跟踪|采购订单|销售订单|订单履约|订单执行|订单跟进|订单确认|order\s+(entry|processing|management|tracking|fulfil[l]?ment|handling|confirmation|administration|coordination)|purchase orders?|sales orders?|customer orders?|process(?:ing)? orders?|SAP|ERP",re.I)
LARGE=re.compile(r"博世|bosch|阿法拉伐|alfa laval|datwyler|德特威勒|西门子|siemens|丹佛斯|danfoss|赛默飞|thermo fisher|艾默生|emerson|伊顿|eaton|捷普|jabil|应用材料|applied materials|德莎|tesa",re.I)
def eligible(title,description=""):
    if EXCLUDE.search(title):return False
    if DIRECT.search(title):return True
    return bool(SUPPORT.search(title) and EVIDENCE.search(description) and (DOMAIN.search(title) or re.search(r"\bassistant\b|助理",title,re.I)))
def niche_employer(company,tags):
    return not LARGE.search(company) and any(x in tags for x in ("小众外企","外企代表处","外企办事处")) and "大型外企" not in tags
if __name__=="__main__":
    assert eligible("Order Support")
    assert eligible("SAP Specialist")
    assert eligible("Solutions Assistant","prepare purchase orders")
    assert eligible("Operations & Administration Specialist","order management")
    assert not eligible("Cost Controller/成本控制专员_XC","ERP delivery")
    assert not eligible("Technology Coordinator (eAxle)_ EM","delivery targets")
    assert not eligible("外贸经理","订单")
    assert not eligible("Marketing Assistant","SAP")
    assert not eligible("Solutions Specialist","supplier development")
    assert not niche_employer("博世（Bosch）",["小众外企"])
    assert not niche_employer("Unknown",["外企"])
    assert niche_employer("Speedgoat",["小众外企"])
    print("Strict niche role policy checks passed")
