(function(root){
'use strict';
function policy(lib,shelf,overrides=root.MY_LIBRARY_SHELF_OVERRIDES||{}){
  const library=lib?.id, code=shelf?.code||shelf?.name;
  const entry=library && code && Object.prototype.hasOwnProperty.call(overrides,library) && Object.prototype.hasOwnProperty.call(overrides[library],code) ? overrides[library][code] : null;
  return {limit:Number.isInteger(entry?.limit)&&entry.limit>=1&&entry.limit<=50?entry.limit:17,
    labels:Array.isArray(entry?.labels)?entry.labels.filter(x=>typeof x==='string'&&x.length>0&&x.length<=80):[]};
}
const api={policy};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.MyLibraryShelfPolicy=api;
})(typeof window!=='undefined'?window:globalThis);
