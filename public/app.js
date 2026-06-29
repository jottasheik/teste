// Estado Global da Aplicação
const state = {
    searchResults: [],
    localResults: [],
    activeTab: 'search',
    selectedProcess: null
};

// URL Base da API Local
const API_BASE_URL = '';

// Elementos do DOM
const dom = {
    tribunalSelect: document.getElementById('tribunal'),
    classeSelect: document.getElementById('classe-codigo-select'),
    classeCustomInput: document.getElementById('classe-codigo-custom'),
    customClasseContainer: document.getElementById('custom-classe-container'),
    comarcaIbgeInput: document.getElementById('comarca-ibge'),
    btnSearch: document.getElementById('btn-search'),
    
    totalImportedCount: document.getElementById('total-imported-count'),
    searchResultsBadge: document.getElementById('search-results-badge'),
    localResultsBadge: document.getElementById('local-results-badge'),
    
    contentSearch: document.getElementById('content-search'),
    contentLocal: document.getElementById('content-local'),
    
    searchPlaceholder: document.getElementById('search-placeholder'),
    localPlaceholder: document.getElementById('local-placeholder'),
    loadingContainer: document.getElementById('loading-container'),
    errorContainer: document.getElementById('error-container'),
    errorTitle: document.getElementById('error-title'),
    errorMsg: document.getElementById('error-msg'),
    
    resultsGrid: document.getElementById('results-grid'),
    localGrid: document.getElementById('local-grid'),
    
    // Modal
    detailModal: document.getElementById('detail-modal'),
    modalTribunal: document.getElementById('modal-tribunal'),
    modalProcessNumber: document.getElementById('modal-process-number'),
    modalClass: document.getElementById('modal-class'),
    modalCourt: document.getElementById('modal-court'),
    modalDate: document.getElementById('modal-date'),
    modalGrau: document.getElementById('modal-grau'),
    modalParties: document.getElementById('modal-parties'),
    modalTimeline: document.getElementById('modal-timeline'),
    modalActionBtn: document.getElementById('modal-action-btn'),
    
    // Toast
    toast: document.getElementById('toast'),
    toastMessage: document.getElementById('toast-message'),
    toastIcon: document.querySelector('.toast-icon')
};

// Inicialização da Página
document.addEventListener('DOMContentLoaded', () => {
    loadLocalProcesses();
    setupEventListeners();
});

// Configurar Listeners de Eventos
function setupEventListeners() {
    // Botão de Busca
    dom.btnSearch.addEventListener('click', searchProcesses);
    
    // Escutar mudança na classe processual para exibir campo customizado se necessário
    dom.classeSelect.addEventListener('change', () => {
        if (dom.classeSelect.value === 'custom') {
            dom.customClasseContainer.style.display = 'block';
            dom.classeCustomInput.focus();
        } else {
            dom.customClasseContainer.style.display = 'none';
            dom.classeCustomInput.value = '';
        }
    });
    
    // Configurar Cliques nas Tags Rápidas (Comarcas)
    document.querySelectorAll('.quick-tag[data-comarca]').forEach(tag => {
        tag.addEventListener('click', () => {
            dom.comarcaIbgeInput.value = tag.getAttribute('data-comarca');
            showToast(`Filtro de Comarca ${tag.textContent} selecionado`, false);
        });
    });
}

// Chamar API de Busca do DataJud
async function searchProcesses() {
    // Resetar UI
    dom.searchPlaceholder.style.display = 'none';
    dom.errorContainer.style.display = 'none';
    dom.resultsGrid.style.display = 'none';
    dom.loadingContainer.style.display = 'flex';
    
    const requestData = {
        tribunal: dom.tribunalSelect.value,
        classe_codigo: (() => {
            if (dom.classeSelect.value === 'custom') {
                return dom.classeCustomInput.value ? parseInt(dom.classeCustomInput.value) : null;
            }
            return dom.classeSelect.value ? parseInt(dom.classeSelect.value) : null;
        })(),
        comarca_ibge: dom.comarcaIbgeInput.value.trim() || null
    };
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/search-datajud`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });
        
        const data = await response.json();
        dom.loadingContainer.style.display = 'none';
        
        if (data.error) {
            showSearchError("Falha na Comunicação", data.message || "Erro retornado pelo proxy local.");
            return;
        }
        
        // Extrair os processos do padrão do Elasticsearch
        const hits = data.hits?.hits || [];
        state.searchResults = hits.map(h => h._source);
        
        renderSearchResults();
        
    } catch (err) {
        dom.loadingContainer.style.display = 'none';
        showSearchError("Erro de Conectividade", `Não foi possível conectar ao servidor local do backend: ${err.message}`);
    }
}

// Renderizar os Resultados de Busca
function renderSearchResults() {
    dom.resultsGrid.innerHTML = '';
    
    if (state.searchResults.length === 0) {
        dom.searchResultsBadge.style.display = 'none';
        showSearchError("Nenhum Processo Encontrado", "A busca não retornou registros com os filtros inseridos.");
        return;
    }
    
    // Atualizar badge da aba
    dom.searchResultsBadge.textContent = state.searchResults.length;
    dom.searchResultsBadge.style.display = 'inline-block';
    
    state.searchResults.forEach(process => {
        const isImported = state.localResults.some(lp => lp.number === process.numeroProcesso);
        const card = createProcessCard(process, isImported, false);
        dom.resultsGrid.appendChild(card);
    });
    
    dom.resultsGrid.style.display = 'grid';
}

// Carregar Processos do Banco de Dados Local
async function loadLocalProcesses() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/pulled-processes`);
        if (!response.ok) throw new Error("Erro de resposta do servidor");
        
        state.localResults = await response.json();
        renderLocalResults();
        
        // Atualizar estatísticas do cabeçalho
        dom.totalImportedCount.textContent = state.localResults.length;
        dom.localResultsBadge.textContent = state.localResults.length;
        
    } catch (err) {
        console.error("Erro ao carregar processos locais:", err);
        showToast("Não foi possível carregar os processos importados.", true);
    }
}

// Renderizar Processos Locais
function renderLocalResults() {
    dom.localGrid.innerHTML = '';
    
    if (state.localResults.length === 0) {
        dom.localPlaceholder.style.display = 'flex';
        dom.localGrid.style.display = 'none';
        return;
    }
    
    dom.localPlaceholder.style.display = 'none';
    
    state.localResults.forEach(item => {
        // O objeto vindo do banco local tem o JSON original dentro do campo `full_json`
        const card = createProcessCard(item.full_json, true, true, item.pulled_at);
        dom.localGrid.appendChild(card);
    });
    
    dom.localGrid.style.display = 'grid';
}

// Criar Elemento Card de Processo
function createProcessCard(process, isImported, isLocalTab, pulledAt = null) {
    const card = document.createElement('div');
    card.className = `process-card ${isImported ? 'imported' : ''}`;
    
    const formattedDate = formatDateString(process.dataAjuizamento);
    const comarcaName = process.orgaoJulgador?.nome || "Não especificado";
    
    // Layout interno do cartão
    card.innerHTML = `
        <div class="card-header">
            <span class="process-number">${process.numeroProcesso}</span>
            <span class="tag-tribunal">${process.tribunal || 'CNJ'}</span>
        </div>
        <div class="card-details">
            <div class="detail-row">
                <i class="fa-solid fa-gavel"></i>
                <div>
                    <span class="label">Classe: </span>
                    <span class="value">${process.classe?.nome || 'Não classificado'} (${process.classe?.codigo || 'N/A'})</span>
                </div>
            </div>
            <div class="detail-row">
                <i class="fa-solid fa-building-columns"></i>
                <div>
                    <span class="label">Órgão Julgador: </span>
                    <span class="value">${comarcaName}</span>
                </div>
            </div>
            <div class="detail-row">
                <i class="fa-solid fa-calendar-days"></i>
                <div>
                    <span class="label">Distribuição: </span>
                    <span class="value">${formattedDate}</span>
                </div>
            </div>
            ${pulledAt ? `
            <div class="detail-row" style="color: var(--color-success)">
                <i class="fa-solid fa-cloud-arrow-down" style="color: var(--color-success)"></i>
                <div>
                    <span class="label" style="color: var(--color-success)">Importado em: </span>
                    <span class="value">${pulledAt}</span>
                </div>
            </div>
            ` : ''}
        </div>
        <div class="card-footer">
            <button class="btn btn-secondary btn-sm" onclick="openProcessDetails('${process.numeroProcesso}', ${isLocalTab})">
                <i class="fa-solid fa-eye"></i> Detalhes
            </button>
            ${isLocalTab ? `
                <button class="btn btn-danger btn-sm" onclick="deleteProcess('${process.numeroProcesso}', event)">
                    <i class="fa-solid fa-trash-can"></i> Excluir
                </button>
            ` : (isImported ? `
                <button class="btn btn-secondary btn-sm" disabled style="opacity: 0.65; cursor: default;">
                    <i class="fa-solid fa-check"></i> Importado
                </button>
            ` : `
                <button class="btn btn-success btn-sm" onclick="pullProcess(${JSON.stringify(process).replace(/"/g, '&quot;')}, event)">
                    <i class="fa-solid fa-cloud-arrow-down"></i> Sincronizar
                </button>
            `)}
        </div>
    `;
    
    return card;
}

// Sincronizar Processo (Puxar para Sistema local)
async function pullProcess(process, event) {
    if (event) event.stopPropagation();
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/pull-process`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(process)
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast("Processo integrado ao sistema com sucesso!");
            await loadLocalProcesses(); // Recarrega lista e atualiza badges
            
            // Se estivermos na aba de busca, redesenhar para mostrar tag de importado
            if (state.activeTab === 'search') {
                renderSearchResults();
            }
        } else {
            showToast("Erro ao importar processo: " + data.message, true);
        }
    } catch (err) {
        showToast("Erro ao conectar com o backend: " + err.message, true);
    }
}

// Excluir Processo do Sistema local
async function deleteProcess(processNumber, event) {
    if (event) event.stopPropagation();
    
    if (!confirm(`Deseja realmente remover o processo ${processNumber} do banco local?`)) {
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/pulled-processes/${processNumber}`, {
            method: 'DELETE'
        });
        
        const data = await response.json();
        if (data.success) {
            showToast("Processo removido com sucesso!");
            await loadLocalProcesses();
            
            // Caso estejamos pesquisando o mesmo processo, re-renderizar para liberar botão de importação
            if (state.activeTab === 'search') {
                renderSearchResults();
            }
        } else {
            showToast("Erro ao excluir: " + data.message, true);
        }
    } catch (err) {
        showToast("Erro de rede ao excluir: " + err.message, true);
    }
}

// Abrir Modal de Detalhes
function openProcessDetails(processNumber, isLocal) {
    // Buscar objeto do processo no estado
    let process = null;
    if (isLocal) {
        const localItem = state.localResults.find(lp => lp.number === processNumber);
        process = localItem?.full_json;
    } else {
        process = state.searchResults.find(sp => sp.numeroProcesso === processNumber);
    }
    
    if (!process) {
        showToast("Erro ao carregar detalhes do processo.", true);
        return;
    }
    
    state.selectedProcess = process;
    
    // Atualizar Cabeçalho do Modal
    dom.modalTribunal.textContent = process.tribunal || 'CNJ';
    dom.modalProcessNumber.textContent = process.numeroProcesso;
    
    // Atualizar Dados Gerais
    dom.modalClass.textContent = `${process.classe?.nome || 'N/A'} (Código CNJ: ${process.classe?.codigo || 'Sem código'})`;
    dom.modalCourt.textContent = process.orgaoJulgador?.nome || "Vara Não Identificada";
    dom.modalDate.textContent = formatDateString(process.dataAjuizamento);
    dom.modalGrau.textContent = process.grau === "G1" ? "1º Grau (Instância Inicial)" : (process.grau === "G2" ? "2º Grau (Tribunal)" : process.grau || "N/A");
    
    // Renderizar Partes
    dom.modalParties.innerHTML = '';
    const partes = process.partes || [];
    if (partes.length === 0) {
        dom.modalParties.innerHTML = `<div class="party-item"><span class="party-name" style="color: var(--text-muted)">Sem informações de partes na API Pública</span></div>`;
    } else {
        partes.forEach(p => {
            const row = document.createElement('div');
            row.className = 'party-item';
            
            const isAtivo = p.tipo.toLowerCase().includes('ativo') || p.tipo.toLowerCase().includes('autor') || p.tipo.toLowerCase().includes('exequente');
            const roleLabel = isAtivo ? 'Polo Ativo' : 'Polo Passivo';
            const roleClass = isAtivo ? 'ativo' : 'passivo';
            
            row.innerHTML = `
                <span class="party-name">${p.nome} <small style="color: var(--text-muted); margin-left: 6px;">(${p.tipoPessoa || 'PF'})</small></span>
                <span class="party-role-badge ${roleClass}">${roleLabel}</span>
            `;
            dom.modalParties.appendChild(row);
        });
    }
    
    // Renderizar Timeline de Movimentações
    dom.modalTimeline.innerHTML = '';
    const movimentos = process.movimentos || [];
    if (movimentos.length === 0) {
        dom.modalTimeline.innerHTML = `<div class="timeline-item"><div class="timeline-title" style="color: var(--text-muted)">Nenhuma movimentação registrada.</div></div>`;
    } else {
        movimentos.forEach(m => {
            const item = document.createElement('div');
            item.className = 'timeline-item';
            
            const formattedTime = formatDateTimeString(m.dataHora);
            
            item.innerHTML = `
                <div class="timeline-dot"></div>
                <div class="timeline-header">
                    <span class="timeline-title">${m.nome}</span>
                    <span class="timeline-date">${formattedTime}</span>
                </div>
                ${m.codigo ? `<div style="font-size: 11px; color: var(--text-muted)">Código TPU: ${m.codigo}</div>` : ''}
            `;
            dom.modalTimeline.appendChild(item);
        });
    }
    
    // Configurar Botão de Ação do Modal (Importar ou Desabilitado se já importado)
    const isAlreadyImported = state.localResults.some(lp => lp.number === process.numeroProcesso);
    dom.modalActionBtn.onclick = null;
    
    if (isAlreadyImported) {
        dom.modalActionBtn.className = "btn btn-secondary";
        dom.modalActionBtn.innerHTML = `<i class="fa-solid fa-check" style="color: var(--color-success)"></i> Já Sincronizado`;
        dom.modalActionBtn.disabled = true;
    } else {
        dom.modalActionBtn.className = "btn btn-success";
        dom.modalActionBtn.innerHTML = `<i class="fa-solid fa-cloud-arrow-down"></i> Sincronizar Processo`;
        dom.modalActionBtn.disabled = false;
        dom.modalActionBtn.onclick = () => {
            pullProcess(process);
            closeModal();
        };
    }
    
    // Exibir Modal
    dom.detailModal.classList.add('active');
}

// Fechar Modal
function closeModal() {
    dom.detailModal.classList.remove('active');
    state.selectedProcess = null;
}

// Copiar Número do Processo no Modal
function copyProcessNumber() {
    if (!state.selectedProcess) return;
    navigator.clipboard.writeText(state.selectedProcess.numeroProcesso)
        .then(() => showToast("Número do processo copiado para a área de transferência!"))
        .catch(err => showToast("Erro ao copiar número: " + err, true));
}

// Alternar entre Abas do Painel
function switchTab(tabName) {
    state.activeTab = tabName;
    
    if (tabName === 'search') {
        document.getElementById('tab-btn-search').classList.add('active');
        document.getElementById('tab-btn-local').classList.remove('active');
        dom.contentSearch.classList.add('active');
        dom.contentLocal.classList.remove('active');
    } else {
        document.getElementById('tab-btn-search').classList.remove('active');
        document.getElementById('tab-btn-local').classList.add('active');
        dom.contentSearch.classList.remove('active');
        dom.contentLocal.classList.add('active');
        loadLocalProcesses(); // Garante atualização
    }
}

// Mostrar Toast de Notificação
let toastTimeout;
function showToast(message, isError = false) {
    clearTimeout(toastTimeout);
    
    dom.toastMessage.textContent = message;
    
    if (isError) {
        dom.toastIcon.className = "fa-solid fa-triangle-exclamation toast-icon";
        dom.toastIcon.style.color = "var(--color-error)";
    } else {
        dom.toastIcon.className = "fa-solid fa-circle-check toast-icon";
        dom.toastIcon.style.color = "var(--color-success)";
    }
    
    dom.toast.classList.add('active');
    
    toastTimeout = setTimeout(() => {
        dom.toast.classList.remove('active');
    }, 4000);
}

// Mostrar Container de Erro de Busca
function showSearchError(title, message) {
    dom.resultsGrid.style.display = 'none';
    dom.errorTitle.textContent = title;
    dom.errorMsg.textContent = message;
    dom.errorContainer.style.display = 'flex';
}

// --- Funções Auxiliares de Formatação de Data ---

function formatDateString(isoString) {
    if (!isoString) return "Data Indefinida";
    try {
        const date = new Date(isoString);
        return date.toLocaleDateString('pt-BR', {timeZone: 'UTC'});
    } catch (e) {
        return isoString;
    }
}

function formatDateTimeString(isoString) {
    if (!isoString) return "";
    try {
        const date = new Date(isoString);
        return date.toLocaleString('pt-BR', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    } catch (e) {
        return isoString;
    }
}
