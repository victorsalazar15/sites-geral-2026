var breadcrumbScript = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": []
  };
  
  var breadcrumbUrls = document.querySelectorAll('.breadcrumb-url');
  if(breadcrumbUrls.length > 0){
    

  breadcrumbUrls.forEach(function(breadcrumbUrl, index) {
    var breadcrumbTitle = breadcrumbUrl.querySelector('.breadcrumb-title');
  
    breadcrumbScript.itemListElement.push({
      "@type": "ListItem",
      "position": index + 1,
      "item": {
        "@id": breadcrumbUrl.href, 
        "name": breadcrumbTitle.textContent.trim() 
      }
    });
  });
  
  var breadcrumbScriptString = JSON.stringify(breadcrumbScript);
  
  var scriptElement = document.createElement("script");
  scriptElement.type = "application/ld+json";
  
  scriptElement.text = breadcrumbScriptString;
  
  document.head.appendChild(scriptElement);

  }