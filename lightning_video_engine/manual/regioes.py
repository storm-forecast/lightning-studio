"""Regiões do kit de alerta manual. Cada uma diz onde buscar raios e nuvens, o mapa de fundo, o fuso, a voz e os textos fixos do vídeo."""
import numpy as np

REGIOES = {
    'br': dict(
        nome='Brasil', pais='BR', contorno='Brasil', idioma='pt', utc=-3, cidade_hora='Brasília', tz='America/Sao_Paulo',
        glm=(-34.5, 6.0, -74.5, -33.0),               # lat0, lat1, lon0, lon1
        nuvens=(-74.0, -34.0, 6.0, -34.0, 0.04),       # lon0, lon1, lat0 (norte), lat1 (sul), passo
        grade=(-74.0, -33.0, -34.0, 5.5),              # previsão: lon0, lon1, lat0, lat1 (0,25° Trovox, 0,75° GFS)
        gfs_passo=0.75,
        mapa='mapa-br.jpg', mapa_ext=(-74.0, -34.0, -34.0, 6.0),
        estados=True, min_pop=30000,
        voz=('pt-BR-FranciscaNeural', '+8%'),
    ),
    've': dict(
        nome='Venezuela', pais='VE', contorno='Venezuela', idioma='es', utc=-4, cidade_hora='Caracas', tz='America/Caracas',
        glm=(-1.0, 14.0, -75.0, -58.0),
        nuvens=(-75.0, -58.0, 13.5, -0.5, 0.03),
        grade=(-73.5, -59.5, 0.5, 12.5),
        gfs_passo=0.5,
        mapa='mapa-ve.jpg', mapa_ext=(-75.0, -58.0, -0.5, 13.5),
        estados=False, min_pop=0,
        voz=('es-VE-PaolaNeural', '+12%'),
    ),
}

# Textos fixos por idioma. As regras editoriais valem aqui: "avisou", não "previu", sem o nome interno dos modelos,
# e todo vídeo termina pedindo inscrição e presente.
TEXTOS = {
    'pt': dict(
        raios='RAIOS', ultima_hora='na última hora', sat='SATÉLITE + RAIOS', radar='RADAR + RAIOS', chuva_sat='CHUVA PELO SATÉLITE',
        nota_ir='Satélite GOES-19 (NOAA): nuvens no infravermelho e raios GLM',
        nota_chuva='Chuva estimada pelo topo das nuvens (GOES-19) · raios GLM',
        nota_radar='Radar RainViewer · raios GLM GOES-19',
        nota_prev={'trovox': 'Previsão: modelo da Trovox (raios e chuva)', 'gfs': 'Previsão: modelo GFS (NOAA) · análise Trovox'},
        prev_titulo='PREVISÃO DA TROVOX', prev_nivel='⚠ PREVISÃO', alerta='⚠ ATENÇÃO, {regiao}',
        leg_nuvens=('nuvens', '−40 °C', '−55 °C', '−65 °C', '−75 °C'),
        leg_chuva=('fraca', 'moderada', 'forte', 'muito forte', 'intensa'),
        leg_radar=('fraca', 'moderada', 'forte', 'intensa', 'extrema'),
        leg_risco=('risco baixo', 'moderado', 'ALTO'),
        risco_de='RISCO DE', riscos=('ALAGAMENTO', 'GRANIZO', 'RAIOS', 'VENTO'), niveis=('ALTO', 'MODERADO', 'BAIXO'),
        topo='topo das nuvens', agora='AGORA', hook_titulo='Atenção, {regiao}!',
        hook_fatos=['+{n} raios em 1 hora', 'Onde estão as tempestades', 'Para onde vão', 'Previsão para hoje'],
        cta_titulo=('INSCREVA-SE', 'Ajude a Trovox', 'a seguir avisando de graça'),
        cta_itens=['Inscreva-se', 'Ative o sininho', 'Mande um presente', 'no Instagram @trovoxtempo'],
        inscreva='INSCREVA-SE', sininho='ative o sininho', presente='MANDE UM PRESENTE', presente_sub='no Instagram @trovoxtempo',
        gratis='Assim seguimos avisando de graça', inscritos='{n} de 1.000 inscritos', ia='Voz e apresentadora com IA',
        pedido_yt='👍 Inscreva-se e ative o sininho. Se o alerta te ajudou, mande um presente no Instagram @trovoxtempo 💚',
        pedido_ig='▶️ Inscreva-se no YouTube: TROVOX TEMPO (link na bio).\n💚 Se este alerta te ajudou, mande um presente neste Reel: assim seguimos avisando de graça.',
        rodape='Não é aviso oficial: siga a Defesa Civil (199). Apresentadora e voz geradas por IA.',
    ),
    'es': dict(
        raios='RAYOS', ultima_hora='en la última hora', sat='SATÉLITE + RAYOS', radar='RADAR + RAYOS', chuva_sat='LLUVIA POR SATÉLITE',
        nota_ir='Satélite GOES-19 (NOAA): nubes en infrarrojo y rayos GLM',
        nota_chuva='Lluvia estimada por el tope de las nubes (GOES-19) · rayos GLM',
        nota_radar='Radar RainViewer · rayos GLM GOES-19',
        nota_prev={'trovox': 'Pronóstico: modelo de Trovox (rayos y lluvia)', 'gfs': 'Pronóstico: modelo GFS (NOAA) · análisis Trovox'},
        prev_titulo='PRONÓSTICO DE TROVOX', prev_nivel='⚠ PRONÓSTICO', alerta='⚠ ATENCIÓN, {regiao}',
        leg_nuvens=('nubes', '−40 °C', '−55 °C', '−65 °C', '−75 °C'),
        leg_chuva=('débil', 'moderada', 'fuerte', 'muy fuerte', 'intensa'),
        leg_radar=('débil', 'moderada', 'fuerte', 'intensa', 'extrema'),
        leg_risco=('riesgo bajo', 'moderado', 'ALTO'),
        risco_de='RIESGO DE', riscos=('INUNDACIÓN', 'GRANIZO', 'RAYOS', 'VIENTO'), niveis=('ALTO', 'MODERADO', 'BAJO'),
        topo='tope de las nubes', agora='AHORA', hook_titulo='¡Atención, {regiao}!',
        hook_fatos=['+{n} rayos en 1 hora', 'Dónde están las tormentas', 'Hacia dónde van', 'Pronóstico para hoy'],
        cta_titulo=('SUSCRÍBETE', 'Ayuda a Trovox', 'a seguir avisando gratis'),
        cta_itens=['Suscríbete', 'Activa la campanita', 'Envíanos un regalo', 'en Instagram @trovoxtempo'],
        inscreva='SUSCRÍBETE', sininho='activa la campanita', presente='ENVÍANOS UN REGALO', presente_sub='en Instagram @trovoxtempo',
        gratis='Así seguimos avisando gratis', inscritos='{n} de 1.000 suscriptores', ia='Voz y presentadora con IA',
        pedido_yt='👍 Suscríbete y activa la campanita. Si la alerta te ayudó, envíanos un regalo en Instagram @trovoxtempo 💚',
        pedido_ig='▶️ Suscríbete en YouTube: TROVOX TEMPO (link en la bio).\n💚 Si esta alerta te ayudó, envíanos un regalo en este Reel: así seguimos avisando gratis.',
        rodape='No es un aviso oficial: sigue a Protección Civil. Presentadora y voz generadas por IA.',
    ),
}


def grade_nuvens(reg):
    lon0, lon1, lat0, lat1, passo = reg['nuvens']
    return np.arange(lon0, lon1, passo), np.arange(lat0, lat1, -passo)
