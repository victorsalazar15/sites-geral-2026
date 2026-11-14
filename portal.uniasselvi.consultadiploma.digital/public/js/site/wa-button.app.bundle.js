(() => {
    "use strict";
    function n(n, t) {
        return `<svg viewBox="0 0 32 32" class="whatsapp-ico"><path d=" M19.11 17.205c-.372 0-1.088 1.39-1.518 1.39a.63.63 0 0 1-.315-.1c-.802-.402-1.504-.817-2.163-1.447-.545-.516-1.146-1.29-1.46-1.963a.426.426 0 0 1-.073-.215c0-.33.99-.945.99-1.49 0-.143-.73-2.09-.832-2.335-.143-.372-.214-.487-.6-.487-.187 0-.36-.043-.53-.043-.302 0-.53.115-.746.315-.688.645-1.032 1.318-1.06 2.264v.114c-.015.99.472 1.977 1.017 2.78 1.23 1.82 2.506 3.41 4.554 4.34.616.287 2.035.888 2.722.888.817 0 2.15-.515 2.478-1.318.13-.33.244-.73.244-1.088 0-.058 0-.144-.03-.215-.1-.172-2.434-1.39-2.678-1.39zm-2.908 7.593c-1.747 0-3.48-.53-4.942-1.49L7.793 24.41l1.132-3.337a8.955 8.955 0 0 1-1.72-5.272c0-4.955 4.04-8.995 8.997-8.995S25.2 10.845 25.2 15.8c0 4.958-4.04 8.998-8.998 8.998zm0-19.798c-5.96 0-10.8 4.842-10.8 10.8 0 1.964.53 3.898 1.546 5.574L5 27.176l5.974-1.92a10.807 10.807 0 0 0 16.03-9.455c0-5.958-4.842-10.8-10.802-10.8z" fill-rule="evenodd"></path></svg>
        <span id='wa-label' class="wa-label"> Quero atendimento! </span>`;
    }
    function t(n) {
        return decodeURIComponent((new RegExp("[?|&]" + n + "=([^&;]+?)(&|#|;|$)").exec(location.search) || [null, ""])[1].replace(/\+/g, "%20")) || null;
    }
    function e(n, t, e) {
        const o = {
                time: new Date(),
                timezone: new Date().getTimezoneOffset() / 60,
                pageon: window.location.pathname,
                referrer: document.referrer,
                previousSites: history.length,
                browserName: navigator.appName,
                browserEngine: navigator.product,
                browserVersion1a: navigator.appVersion,
                browserVersion1b: navigator.userAgent,
                browserLanguage: navigator.language,
                browserOnline: navigator.onLine,
                browserPlatform: navigator.platform,
                javaEnabled: navigator.javaEnabled(),
                dataCookiesEnabled: navigator.cookieEnabled,
                dataCookies1: document.cookie,
                sizeScreenW: screen.width,
                sizeScreenH: screen.height,
                sizeInW: innerWidth,
                sizeInH: innerHeight,
                sizeAvailW: screen.availWidth,
                sizeAvailH: screen.availHeight,
                scrColorDepth: screen.colorDepth,
                scrPixelDepth: screen.pixelDepth,
            },
            i = new Headers();
        i.append("Content-Type", "application/json");
        const a = JSON.stringify(
            Object.assign(
                {},
                {
                    version: 1,
                    trackingId: n.trackingID,
                    clientId: n.clientId,
                    buttonId: n.buttonId || "oc-wa-button",
                    type: e,
                    campaignName: t.utm_campaign,
                    campaignSource: t.utm_source,
                    campaignMedium: t.utm_medium,
                    documentHostname: location.hostname,
                    documentPage: window.location && window.location.pathname,
                    documentTitle: document.title,
                },
                o
            )
        );
        fetch("https://us-central1-prod-data-warehouse-312114.cloudfunctions.net/collect", { method: "POST", headers: i, body: a })
            .then((n) => n.text())
            .then((n) => console.log(n))
            .catch((n) => console.log("error", n));
    }
    function o(n, t, o = !0) {
        var i;
        e(window.waButtonConfig, t, "click"),
        (function (n, t = !0) {
            let message = '';
            if (checkCampaign()) {
                message = `https://api.whatsapp.com/send?phone=${n.wabNumber}&text=${encodeURI(`Quero a promo 65% OFF do Mion 🤑`)}`;
            } else {
                message = `https://wa.me/${n.wabNumber}?text=${encodeURI(`Olá! Gostaria de ser atendido(a).\n\nO código do meu atendimento é: ${n.anonymousClientID}`)}`;
            }
    
            const e = document.createElement("a");
            e.setAttribute("href", message); // Use 'message' here
            t && ("Apple Computer, Inc." !== navigator.vendor && (e.setAttribute("target", "_blank"), e.setAttribute("rel", "noopener")), (e.style.display = "none"), document.body.appendChild(e));
            e.click();
            e.remove();
        })(n, o); // Pass 'n' instead of 'message'
    }
    function openWa(n,t){
        let element = document.getElementById("wa-label");
        if (window.getComputedStyle(element).display === 'block'){
            o(n, t);
        }
        element.style.display = 'block';
        
        setTimeout(function() {
            element.style.display = 'none';
        }, 4000);
    }
    function i(n) {
        (window.waButtonConfig.anonymousClientID = n.anonymousClientID), (window.waButtonConfig.clientId = n.clientId), (window.waButtonConfig.trackingID = n.trackingID), (window.ocUtms = n.ocUtms);
    }
    function checkCampaign(){
        let gtmParams = getUtmParameters();
        // Verificar se as chaves existem e têm os valores corretos
        if (
            gtmParams.utm_campaign == "caldeirao-mion-24-2" &&
            gtmParams.utm_medium == "referral" &&
            gtmParams.utm_source == "tv"
        ) {
            return true
        } 
        return false
    }
    function getUtmParameters() {
		let params = {};
		let queryString = window.location.search.substring(1);
		
		let queryParams = queryString.split("&");
		
		$.each(queryParams, function(index, param) {
			let paramPair = param.split("=");
			let key = paramPair[0];
			let value = paramPair[1] ? decodeURIComponent(paramPair[1]) : '';
			
			if (key.startsWith("utm")) {
				if (!params[key]) {
					params[key] = value;
				} else {
					params[key] += `,${value}`;  
				}
			}
		});
		
		return params;
	}
    const a = new URLSearchParams(window.location.search),
        r = a.get("retailerId");
    var c;
    r && (window.waButtonConfig = { redirectOnly: !0, retailerId: r, index: a.get("index"), wabNumber: a.get("wabNumber") }),
        window.waButtonConfig &&
            (window.waButtonConfig.buttonId ||
                window.waButtonConfig.redirectOnly ||
                document.body.appendChild(
                    (function (t) {
                        const e = document.createElement("div");
                        switch (t.type) {
                            case "button":
                                e.innerHTML = `\n      <button id="oc-wa-button"\n        style="\n       z-index:9999;\n   border: 0;\n          outline: none;\n          border-radius: 40px;\n              color: ${
                                    t.textColor

                                };\n          background-color: #25D366;\n          font-size: 1rem;\n     padding: 8px 9px;\n          margin: 15px 13px;\n          bottom: 0px;\n       ${
                                    t.position
                                }: 0px;\n          position: fixed;\n          cursor: pointer;      display: flex; align-items: center;">\n        <span>\n          ${t.text || ""}\n        </span>\n        ${n(
                                    t,
                                    'style="margin-bottom: -10px;width: 32px;height: 32px;"'
                                )}\n      </button>\n      `;
                                break;
                            default:
                                e.innerHTML = `\n      <a id="wa-oc-button" style="max-width: 100px; max-height: 100px; ${t.position}: 0px; bottom: 0px; position: fixed;">\n        ${n(t)}\n      </a>\n      `;
                        }
                        return e;
                    })(window.waButtonConfig.button)
                ),
            (function (n) {
                const e = localStorage.getItem(n);
                let o = !0;
                if (e) {
                    const n = JSON.parse(e);
                    (a = n.expiresIn), new Date() > a || (i(n), (o = !1));
                }
                var a, r, c, d;
                if (o) {
                    const e = "xxxxxxxx".replace(/[xy]/g, function (n) {
                            var t = (16 * Math.random()) | 0;
                            return ("x" == n ? t : (3 & t) | 8).toString(16);
                        }),
                        o = {
                            anonymousClientID: ((d = e), `@${d}-${window.waButtonConfig.retailerId}-${window.waButtonConfig.index}`),
                            clientId: e,
                            trackingID: n,
                            ocUtms: { utm_source: t("utm_source"), utm_medium: t("utm_medium"), utm_content: t("utm_content"), utm_campaign: t("utm_campaign"), utm_term: t("utm_term") },
                            expiresIn: ((r = new Date()), 7, (c = new Date(r)), c.setDate(c.getDate() + 7), c),
                        };
                    localStorage.setItem(n, JSON.stringify(o)), i(o);
                }
            })(`OC-${window.waButtonConfig.retailerId}-${window.waButtonConfig.index || 1}`),
            e(window.waButtonConfig, window.ocUtms, "pageView"),
            (c = window.ocUtms),
            window.addEventListener("locationchange", function () {
                e(window.waButtonConfig, c, "pageView");
            }),
            window.waButtonConfig.redirectOnly
                ? o(window.waButtonConfig, window.ocUtms, !1)
                : (function (n, t) {
                      const e = document.getElementById(n.buttonId || "oc-wa-button");
                      e &&
                          (e.removeAttribute("href"),
                          e.addEventListener("click", () => {
                              openWa(n,t)
                            //   o(n, t);
                          }),
                          (e.style.cursor = "pointer"));
                  })(window.waButtonConfig, window.ocUtms));


})();
