function retira_acentos(str) {
    if(!str) return null;
    return str.normalize("NFD").replace(/[^a-zA-Zs/0-9. -+]/g, "");
}   

function convert_uppercase(str) {
    if(!str) return null;
    return str.toUpperCase();
}  

function productImpressionDetails(curso_codigo, curso_nome, curso_tipo, polo_nome, valor_mensalidade, curso_modalidade, area_interesse, cidade, estado, formacao){
    curso_codigo = curso_codigo == '' ? undefined : retira_acentos(curso_codigo);
    curso_nome = curso_nome == '' ? undefined : retira_acentos(curso_nome);
    curso_tipo = curso_tipo == '' ? undefined : retira_acentos(curso_tipo);
    polo_nome = polo_nome == '' ? undefined : convert_uppercase(retira_acentos(polo_nome));
    valor_mensalidade = valor_mensalidade == '' ? undefined : valor_mensalidade;
    curso_modalidade = curso_modalidade == '' ? undefined : convert_uppercase(retira_acentos(curso_modalidade));
    area_interesse = area_interesse == '' ? '' : retira_acentos(area_interesse);
    cidade = cidade == '' ? undefined : retira_acentos(cidade);
    estado = estado == '' ? undefined : retira_acentos(estado);
    formacao = formacao == '' ? 'N/A' : convert_uppercase(retira_acentos(formacao));

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'eec.impressionsDetail',
        eventCategory: 'enhanced ecommerce',
        eventAction: 'product detail impression',
        eventLabel: curso_nome,
        interactiveEvent: 'false',
        ecommerce: {
            detail: {
                products: [{
                    id: curso_codigo,
                    name: curso_nome,
                    category: curso_tipo,
                    category2: area_interesse??'',
                    category4: cidade,
                    category5: estado,
                    brand: polo_nome,
                    price: valor_mensalidade,
                    variant: curso_modalidade,
                    curso_tipo: formacao
                }]
            }
        }
    };

    window.dataLayer.push(dataObject);

}

function promotionsImpressions(banners){
    var _banners = [];

    $.each(banners, function(key, value){
        _banners.push({
            id: value.id == '' ? undefined : value.id,
            name: value.nome == '' ? undefined : value.nome,
            creative: value.criativo == '' ? undefined : value.criativo,
            position: value.posicao == '' ? undefined : value.posicao
        });
    });

    window.dataLayer = window.dataLayer || [];

    window.dataLayer.push({
        event: 'eec.promotionImpression',
        eventCategory: 'enhanced ecommerce',
        eventAction: 'promotion impression',
        eventLabel: undefined,
        interactiveEvent: 'false',
        ecommerce: {
            promoView: {
                promotions: _banners
            }
        }
    });
}

function promotionClick(codigo_banner, nome_banner, criativo_banner, posicao_banner){
    codigo_banner = codigo_banner == '' ? undefined : codigo_banner;
    nome_banner = nome_banner == '' ? undefined : retira_acentos(nome_banner);
    criativo_banner = criativo_banner == '' ? undefined : retira_acentos(criativo_banner);
    posicao_banner = posicao_banner == '' ? undefined : posicao_banner;

    window.dataLayer = window.dataLayer || [];

    window.dataLayer.push({
        event: 'promotionClick',
        eventCategory: 'enhanced ecommerce',
        eventAction: 'promotion click',
        eventLabel: undefined,
        interactiveEvent: 'true',
        ecommerce: {
            promoClick: {
                promotions: [{
                    id: codigo_banner,
                    name: nome_banner,
                    creative: criativo_banner,
                    position: posicao_banner
                }]
            }
        }
    });
}

function eventClick(category, action, label){
    category = category == '' ? undefined : retira_acentos(category);
    action = action == '' ? undefined : retira_acentos(action);
    label = label == '' ? undefined : retira_acentos(label);

    window.dataLayer = window.dataLayer || []; 
    
    window.dataLayer.push({
        event: 'ga.event',
        eventCategory: category,
        eventAction: action,
        eventLabel: label,
    });
}

function productImpressionCourse(curso_codigo, curso_nome, curso_tipo, polo_nome, valor_mensalidade, curso_modalidade, area_interesse, cidade, estado, formacao){
    curso_codigo = curso_codigo == '' ? undefined : retira_acentos(curso_codigo);
    curso_nome = curso_nome == '' ? undefined : retira_acentos(curso_nome);
    curso_tipo = curso_tipo == '' ? undefined : retira_acentos(curso_tipo);
    polo_nome = polo_nome == '' ? '' : convert_uppercase(retira_acentos(polo_nome));
    valor_mensalidade = valor_mensalidade == '' ? undefined : valor_mensalidade;
    curso_modalidade = curso_modalidade == '' ? undefined : convert_uppercase(retira_acentos(curso_modalidade));
    area_interesse = area_interesse == '' ? '' : retira_acentos(area_interesse);
    cidade = cidade == '' ? '' : retira_acentos(cidade);
    estado = estado == '' ? '' : retira_acentos(estado);
    formacao = formacao == '' ? 'N/A' : convert_uppercase(retira_acentos(formacao));

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'eec.impressionsCourse',
        eventCategory: 'enhanced ecommerce',
        eventAction: 'product detail impression',
        eventLabel: curso_nome,
        interactiveEvent: 'false',
        ecommerce: {
            detail: {
                products: [{
                    id: curso_codigo,
                    name: curso_nome,
                    category: curso_tipo,
                    category2: area_interesse,
                    category4: cidade,
                    category5: estado,
                    brand: polo_nome,
                    price: '',
                    variant: curso_modalidade,
                    curso_tipo: formacao,
                }]
            }
        }
    };


    window.dataLayer.push(dataObject);

}

function ViewPromotion(promotion_id, promotion_name, creative_name, creative_slot){
    if(!promotion_id || !promotion_name){
        return;
    }

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'view_promotion',
        ecommerce: {
            promoView: {
                promotions: [{
                    promotion_id: promotion_id,
                    promotion_name: promotion_name,
                    creative_name: creative_name,
                    creative_slot: creative_slot
                }]
            }
        }
    };
    window.dataLayer.push(dataObject);

}

function SelectPromotion(promotion_id, promotion_name, creative_name, creative_slot){
    if(!promotion_id || !promotion_name){
        return;
    }

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'select_promotion',
        ecommerce: {
            promoClick: {
                promotions: [{
                    promotion_id: promotion_id,
                    promotion_name: promotion_name,
                    creative_name: creative_name,
                    creative_slot: creative_slot
                }]
            }
        }
    };
    window.dataLayer.push(dataObject);

}

function clickCardCursosBusca(name, modality, course_type, price){
    if(!name || !modality)
        return

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'click_card_cursos_busca',
        nome_curso: name,
        modalidade_curso: modality,
        categoria_curso: course_type,
        valor: price
    }
    window.dataLayer.push(dataObject);
}

function clickModalidadeCursosBusca(modality){
    if(!modality)
        return

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'click_modalidade_cursos_busca',
        modalidade_curso: modality
    }
    window.dataLayer.push(dataObject);
}

function clickCategoriaCursosBusca(course_type){
    if(!course_type)
        return

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'click_categoria_cursos_busca',
        categoria_curso: course_type
    }

    window.dataLayer.push(dataObject);
}

function clickFiltroCursosBusca(course_type){

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'click_filtro_cursos_busca',
        categoria_curso: course_type
    }

    window.dataLayer.push(dataObject);
}

function onSelectedField(field, value){

    window.dataLayer = window.dataLayer || [];

    let dataObject = {
        event: 'select_course_interact',
        campo: field,
        value: value.trim()
    }
    window.dataLayer.push(dataObject);
}