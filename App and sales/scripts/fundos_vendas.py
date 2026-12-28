"""Cria apenas os dois fundos. As medidas e os gráficos são do Power BI."""
from PIL import Image, ImageDraw, ImageFont


def gerar_fundos(recursos, titulo_painel, cores):
    """Desenha as molduras e os textos fixos no projeto recém-criado."""
    marinho,azul,quadro,divisa = '#090D1B','#10162B','#151C34','#2A3551'
    branco, cinza = '#F5F8FF', '#AEBBD5'
    ciano, lilas, menta, laranja = (cores[k] for k in ("ciano","lilas","menta","laranja"))
    recursos.mkdir(parents=True,exist_ok=True)
    def desenhar(detalhes):
        # O desenho em resolução dupla mantém as linhas e os textos nítidos.
        S = 2
        img=Image.new('RGB',(1600*S,900*S),marinho)
        d=ImageDraw.Draw(img)
        def caixa(x,y,w,h,cor,borda=None,r=12,linha=1):
            d.rounded_rectangle((x*S,y*S,(x+w)*S,(y+h)*S),radius=r*S,fill=cor,outline=borda,width=linha*S)
        def traco(pontos,cor,largura=1):
            d.line([(int(x*S),int(y*S)) for x,y in pontos],fill=cor,width=largura*S,joint='curve')
        def txt(x,y,texto,tamanho=16,cor=cinza,peso='normal',centro=False):
            f={'normal':'segoeui','semibold':'seguisb','bold':'segoeuib'}[peso]
            fonte=ImageFont.truetype('C:/Windows/Fonts/'+f+'.ttf', tamanho*S)
            d.text((x*S,y*S),texto,fill=cor,font=fonte,anchor='mm' if centro else 'lm')
        def ponto(x,y,r,cor):
            d.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=cor)
        def painel(x,y,w,h,titulo,sub,cor,icone):
            caixa(x,y,w,h,quadro,divisa)
            txt(x+23,y+29,titulo,22,branco,'semibold')
            txt(x+23,y+57,sub,16,cinza)
            a,b=x+w-43,y+34
            if icone=='linha':
                traco([(a-15,b+7),(a-5,b-4),(a+4,b+1),(a+15,b-11)],cor,2)
                for i,j in [(-15,7),(-5,-4),(4,1),(15,-11)]: ponto(a+i,b+j,3,cor)
            elif icone=='anel':
                ponto(a,b,12,cor)
                ponto(a,b,8,quadro)
                traco([(a,b-13),(a,b),(a+13,b)],quadro,2)
            elif icone=='barras':
                for j,wid in enumerate((25,18,11)):
                    caixa(a-10,b-10+j*8,wid,4,cor,None,2)
            elif icone=='pessoa':
                ponto(a,b-6,6,cor)
                ponto(a,b-6,4,quadro)
                d.arc(((a-11)*S,(b+1)*S,(a+11)*S,(b+20)*S),180,360,fill=cor,width=2*S)
            elif icone=='check':
                ponto(a,b,12,cor)
                ponto(a,b,10,quadro)
                traco([(a-5,b),(a-1,b+4),(a+6,b-4)],cor,2)
        caixa(0,0,1600,110,azul,None,0)
        traco([(0,110),(1600,110)],divisa)
        # Símbolo do painel de vendas
        caixa(28,29,52,52,'#112B3D','#2C6879',13)
        for i,h in enumerate((11,19,28)):
            caixa(40+10*i,69-h,7,h,[menta,ciano,branco][i],None,2)
        titulo = 'Conferência' if detalhes else titulo_painel
        tamanho = 29
        while d.textlength(titulo, font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', tamanho*S)) > 280*S:
            tamanho -= 1
        txt(96,40,titulo,tamanho,branco,'bold')
        txt(97,75,'DETALHES DOS PEDIDOS' if detalhes else 'VISÃO GERAL',15,ciano,'semibold')
        for x in (390,711,983,1291):
            traco([(x,24),(x,86)],divisa)
        for x,label in [(550,'FATURAMENTO'),(847,'VENDAS'),(1137,'TICKET MÉDIO')]:
            txt(x,30,label,15,cinza,'semibold',True)
        txt(1320,29,'REVISAR' if detalhes else 'MÊS DA VENDA',15,cinza,'semibold')
        if not detalhes:
            painel(24,132,927,343,'Faturamento por mês','Somente vendas com data válida',ciano,'linha')
            painel(971,132,605,343,'Vendas por estado','Participação de cada UF no número de vendas',lilas,'anel')
            painel(24,495,563,350,'Produtos','Faturamento por produto',lilas,'barras')
            painel(607,495,515,350,'Vendedores','Faturamento por vendedor',menta,'pessoa')
            painel(1142,495,434,350,'Qualidade dos dados','Confira os pedidos na aba Detalhes',laranja,'check')
            for k,(titulo,sub,cor) in enumerate([
                ('Sem data válida','Linhas sem mês definido',laranja),
                ('Sem valor total','Linhas sem total informado',lilas),
                ('Fora do gráfico mensal','Receita sem data válida',ciano)]):
                y=579+k*85
                caixa(1162,y,394,76,'#1C2542','#2B3759',8)
                caixa(1162,y+15,4,46,cor,None,2)
                txt(1180,y+23,titulo,17,branco,'semibold')
                txt(1180,y+50,sub,14,cinza)
        else:
            painel(24,132,1552,561,'Detalhes das vendas','A coluna Revisar indica os campos ausentes ou inválidos de cada registro.',ciano,'check')
            caixa(24,713,1552,132,quadro,divisa)
            txt(48,745,'Como conferir os dados',21,branco,'semibold')
            txt(48,782,'Use o filtro Revisar para localizar pendências. Corrija uma cópia da planilha, exporte de novo e clique em Atualizar.',18)
            txt(48,814,'O ticket médio divide o faturamento pelos IDs de venda distintos, incluindo pedidos sem valor total.',18)
        ponto(35,872,5,menta)
        txt(51,871,'VENDAS     /     '+'02' if detalhes else 'VENDAS     /     01',14,cinza,'semibold')
        txt(1430,871,'VALORES EM R$',14,cinza,'semibold')
        img.save(recursos / ('detalhes.png' if detalhes else 'painel.png'))

    desenhar(False)
    desenhar(True)
