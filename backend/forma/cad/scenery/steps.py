"""«Come si monta»: what is pushed in, glued or screwed, in order, in plain words."""
from __future__ import annotations


def hold(c):
    """How a peg stays in its hole with this clearance."""
    return 'entra a pressione, senza colla' if c <= .1 else 'entra a mano e si ferma con una goccia di colla' if c <= .3 else 'entra con molto gioco: riempilo con colla densa'


def tree(t, c, hole=False):
    from .trees import grown, leaves_of
    if t.kind == 'bare' or leaves_of(t) == 'none':
        out = [('Ogni albero' if t.copies > 1 else 'L’albero') + ' senza chioma è un pezzo solo.' if t.kind != 'bare' else 'L’albero spoglio è un pezzo solo.']
    elif grown(t):
        out = ['Tieni i ciuffi in ordine di numero: ognuno ha la misura del suo ramo.', f'Infila ogni ciuffo sul perno in punta al suo ramo, cominciando dai più bassi: {hold(c)}. Tieni fermo il ramo con due dita vicino alla punta.']
    elif t.kind == 'bush':
        out = ['Incolla il piolo nel foro sotto il cespuglio.'] if t.stand == 'peg' else ['Il cespuglio è un pezzo solo.']
    else:
        out = [f'Infila la chioma sul perno in cima al tronco fino in fondo: {hold(c)}.']
    if hole:
        return out + ['Infila il piede del tronco nel suo foro della collina. Senza colla resta smontabile.']
    if t.stand == 'peg':
        return out + ['Infila il piede in un foro del diametro indicato nelle note.']
    return out + ['Sta in piedi da solo sulla sua base; per fissarlo a un pavimento usa una goccia di colla.']


def ground(c, H):
    out, T = [], H.T
    if T.rails and T.rails.feet():
        out.append('Prima metti sul tavolo i piedi dei sostegni della pista, poi cala il terreno sopra: ogni piede entra nella sua sede. Le colonne si infilano dall’alto, nei fori.')
    if T.rails and T.rails.tools()[0]:
        out.append('Incolla i portali di pietra nelle sedi intorno agli imbocchi delle gallerie.')
    if len(H.pins):
        out.append(f'Affianca le tessere nell’ordine dei numeri e infila le spine (Ø {2 * H.pins[0].r:g} mm) per metà in ogni lato: ogni spina {hold(c.clearance)}.')
        out.append('Per una scena smontabile incolla le spine in una sola delle due tessere.')
    elif H.nx * H.ny > 1:
        out.append('Affianca le tessere nell’ordine dei numeri e incolla i bordi.')
    if T.cave and T.cave.c.lid:
        out.append('Incolla le spine del tetto nella base, poi appoggia il tetto sopra: si toglie sollevandolo.')
    from .trees import leaves_of
    if any(leaves_of(q.tree) == 'tufts' for q in H.sites):
        out.append(f'Infila i ciuffi sui perni in punta ai rami, seguendo i numeri: {hold(c.clearance)}.')
    if any(leaves_of(q.tree) == 'one' and q.tree.kind != 'bush' for q in H.sites):
        out.append(f'Infila ogni chioma sul perno del suo tronco: {hold(c.clearance)}.')
    if H.sites:
        out.append('Infila gli alberi nei fori della collina. Senza colla restano smontabili.')
    return out or ['È un pezzo solo: non c’è niente da montare.']


def paving(c, keys):
    if not keys:
        return ['Appoggia i pezzi uno accanto all’altro e incollali al piano.']
    return ['Capovolgi due pezzi vicini e accostali: sotto, a metà del bordo, ognuno ha mezza sede a farfalla.',
            f'Spingi la chiave a farfalla nella sede con lo smusso in avanti: {hold(c)}.', 'Gira tutto: la chiave resta nascosta sotto.']


def bench(b, c):
    if b.style == 'stone':
        return [f'Infila i perni dei due piedi nei fori sotto la seduta: ogni piede {hold(c)}.', 'Appoggia la panchina e, se vuoi, fissala al pavimento con una goccia di colla.']
    return [f'Infila le due linguette di ogni fianco nelle sedi sotto la seduta: ogni parte {hold(c)}.', 'Appoggia la panchina e, se vuoi, fissala al pavimento con una goccia di colla.']


def lamp(l, c):
    led, out = l.led != 'none', []
    if led:
        out.append('Collega i fili al LED con la sua resistenza (o usa un LED già cablato) e prova che si accenda.')
        out.append(f'Infila il LED da {l.led} mm da sotto nella testa, finché il bordino si ferma: la punta entra nella lanterna.')
    if l.style == 'wall':
        if led:
            out.append('Fai passare i fili nel braccio fino al foro dietro la piastra.')
        out.append('Infila la testa sul perno del braccio' + (': il perno blocca il LED.' if led else '.'))
    else:
        if led:
            out.append('Fai scendere i fili ' + ('nei due bracci e poi ' if l.style == 'double' else '') + 'nel palo, falli uscire sotto la base e sistemali nella scanalatura.')
        if l.style == 'double':
            out.append('Infila le due teste sui bracci e i bracci in cima al palo.')
        else:
            out.append('Infila la testa in cima al palo' + (': il palo blocca il LED.' if led else '.'))
        out.append('Infila il palo nella base.')
    out.append('Metti il vetro nella testa e il tetto sul vetro. Lascia il tetto senza colla per poter cambiare il LED.' if led else 'Metti il vetro nella testa e il tetto sul vetro.')
    out.append(f'Ogni pezzo {hold(c)}.')
    if l.style == 'wall':
        out.append('Avvita la piastra al muro con due viti M2 × 8 mm (con dado dietro una parete sottile, oppure in un foro da 1,6 mm nella plastica).')
    return out


def fountain(f, c, cut=False):
    out = []
    if cut:
        out.append('Unisci gli spicchi della vasca con le spine e la colla.')
    if f.tube:
        out.append(f'Passa il tubo da {f.tube:g} mm nella scanalatura sotto la vasca e ' + ('dietro la parete, fino al beccuccio.' if f.style == 'wall' else 'su per la colonna, fino in cima.'))
    if f.led != 'none':
        out.append(f'Infila i LED da {f.led} mm da sotto nelle sedi e porta i fili fuori dalla scanalatura: la luce passa dal fondo sottile.')
    if f.style == 'wall':
        out.append('Cala la parete nella fessura dietro la vasca, con il beccuccio verso l’acqua, e incollala.')
    else:
        out.append(f'Infila il perno della colonna nella sede al centro della vasca: {hold(c)}.')
    if f.water:
        first = 'Appoggia il disco dell’acqua sul gradino della vasca'
        out.append(first + (', prima di infilare la colonna.' if f.style != 'wall' else ', senza colla.'))
    return out


def village(c, L, keys):
    out = ['Pavimento. ' + ' '.join(paving(c.clearance, keys))]
    kinds = {s.kind for s in L.spots}
    if 'fountain' in kinds:
        out.append('Fontana. ' + ' '.join(fountain(L.fountain, c.clearance)))
    if 'lamp' in kinds:
        out.append('Lampioni. ' + ' '.join(lamp(L.lamp, c.clearance)))
        if L.lamp.led != 'none':
            out.append('Fai scendere i fili dei lampioni nei fori della piazza prima di incollare le basi.')
    if 'bench' in kinds:
        out.append('Panchine. ' + bench(c.bench, c.clearance)[0])
    if 'tree' in kinds:
        out.append('Alberi. ' + tree(c.tree, c.clearance)[0])
    return out + ['Metti ogni pezzo al suo posto come nell’anteprima e fissalo alla piazza con una goccia di colla.']


def sample(c):
    from .sample import gaps
    return ['Stampa il provino con lo stesso materiale e le stesse impostazioni del pezzo vero.',
            'Prova la spina nei cinque fori: le tacche dicono quale foro è. ' + ', '.join(f'{i + 1} = {g:g} mm' for i, g in enumerate(gaps(c))) + '.',
            'Scegli il foro in cui la spina entra spingendo con le dita e non cade, poi scrivi quel valore in «Gioco degli incastri».',
            f'Prova anche la chiave a farfalla nella sua sede: è fatta con il gioco scelto ora ({c:g} mm).']
