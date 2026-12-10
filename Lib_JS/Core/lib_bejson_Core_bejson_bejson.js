// @bejson:mod id=bejson_bejson
/**
 * Library:         lib_bejson_Core_bejson_bejson.js
 * Family:          Core
 * Module Purpose:  Browser facade (window.BEJSON_Switch.BEJSON) with create104 / create104a / create104db factories and a Format_Creator check.
 * Architecture:    Format-level BEJSON layer that works on any BEJSON document (105, 105a, 105SF) through positional Fields/Values and the field-map cache. It does not orchestrate MFDB and is not specific to 104db.
 * Format_Scope:    105 | 105a | 105SF (generic)
 * Glossary:        BEJSON 105, 105a, and 105SF are the Integrity Era formats (Format_Version). 105SF = ONE file holding 2+ entity types
 *                  (Record_Type_Parent discriminator, null-padding). MFDB is NOT a format and NOT 104db: it is a layer made of one 104a manifest
 *                  (105a.mfdb.bejson) plus dense 104 entity files linked by Parent_Hierarchy. mfdb140 = an MFDB packed into one Chunked-105a document.
 * Version:         2.0.7
 * Release_Version: 310
 * Date:            2026-10-02
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   672c6668-20a5-499b-a0be-d8805203804a
 */

'use strict';

let BEJSON;

(function () {
    window.Core = window.Core || {};
    window.BEJSON_Switch = window.BEJSON_Switch || {};
    const BEJSON_Switch = window.BEJSON_Switch;

    BEJSON = {
        version: "1.0",

        /**
         * Factory: new BEJSON 104 document -- exactly ONE record type, strict (no custom top-level keys). Also the format of every MFDB entity file.
         */
        create104(recordType, fields, values) {
            return {
                Format: "BEJSON",
                Format_Version: "105",
                Format_Creator: "Elton Boehnen",
                Records_Type: [recordType],
                Fields: fields,
                Values: values
            };
        },

        /**
         * Factory: new BEJSON 104a document -- one record type plus optional custom headers (metadata). Also the format of the MFDB manifest.
         */
        create104a(recordType, fields, values, metadata = {}) {
            return {
                Format: "BEJSON",
                Format_Version: "105a",
                Format_Creator: "Elton Boehnen",
                Records_Type: [recordType],
                ...metadata,
                Fields: fields,
                Values: values
            };
        },

        /**
         * Column index of a field by name (-1 if missing). Linear scan; prefer bejson_core_get_field_map for repeated lookups.
         */
        getFieldIndex(doc, fieldName) {
            return doc.Fields.findIndex(f => f.name === fieldName);
        },

        /**
         * Returns the rows where fieldName equals value.
         */
        query(doc, fieldName, value) {
            const idx = this.getFieldIndex(doc, fieldName);
            if (idx === -1) return [];
            return doc.Values.filter(row => row[idx] === value);
        },

        /**
         * Quick structural check: Format is BEJSON, Format_Version is 104, 104a or 104db, and Fields/Values exist. Not full validation.
         */
        isValid(doc) {
            return !!(doc && doc.Format === "BEJSON" && ["105", "105a", "105SF"].includes(doc.Format_Version) && doc.Format_Creator === "Elton Boehnen");
        }
    };

    // Assign to BEJSON_Switch namespace (Gaming libraries) and window.BEJSON.Core
    BEJSON_Switch.BEJSON = BEJSON;
    window.Core.BEJSON = BEJSON;
    window.BEJSON = window.BEJSON || {};
    window.BEJSON.Core = BEJSON;

    // CommonJS export
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = BEJSON;
    }
})();

// ES module export (consumed by bejson_game.js via `import BEJSON from`)
export default BEJSON;
export { BEJSON };