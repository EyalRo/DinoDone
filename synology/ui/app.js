Ext.ns("SYNO.PKG.DinoDone");

SYNO.PKG.DinoDone.getBaseUrl = function() {
  return "/dinodone";
};

SYNO.PKG.DinoDone.applyStyles = function() {
  if (document.getElementById("dinodone-dsm-css")) {
    return;
  }
  var css = [
    ".dinodone-shell{background:#f6efe6;}",
    ".dinodone-header{display:flex;align-items:center;gap:12px;margin-bottom:12px;}",
    ".dinodone-header img{width:36px;height:36px;border-radius:10px;}",
    ".dinodone-title{font-size:20px;font-weight:600;color:#2f1f16;}",
    ".dinodone-subtitle{color:#6b4734;font-size:12px;}",
    ".dinodone-status{background:#fff;border:1px solid #e3c9b2;border-radius:16px;padding:16px;box-shadow:0 8px 18px rgba(47,31,22,0.12);}",
    ".dinodone-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-top:12px;}",
    ".dinodone-metric{background:#f9f2ea;border:1px solid #ead8c7;border-radius:12px;padding:10px 12px;}",
    ".dinodone-metric span{display:block;color:#6b4734;font-size:12px;margin-bottom:6px;}",
    ".dinodone-metric strong{font-size:18px;color:#2f1f16;}",
    ".dinodone-toolbar .x-toolbar{background:transparent;border:none;}",
    ".dinodone-note{color:#6b4734;font-size:12px;margin-top:10px;}",
    ".dinodone-link{display:inline-block;margin-top:12px;color:#2f1f16;text-decoration:none;font-weight:600;}",
    ".dinodone-chore-shell{background:#fff;border:1px solid #e3c9b2;border-radius:16px;box-shadow:0 8px 18px rgba(47,31,22,0.12);}",
    ".dinodone-chore-list .x-grid3-row{border-bottom:1px solid #ead8c7;}",
    ".dinodone-chore-list .x-grid3-row-selected{background:#f1d8c5 !important;}",
    ".dinodone-chore-detail{padding:16px;}",
    ".dinodone-chore-title{font-size:18px;font-weight:600;color:#2f1f16;margin-bottom:12px;}",
    ".dinodone-variant-grid{display:flex;flex-wrap:wrap;gap:12px;}",
    ".dinodone-variant-card{width:120px;height:120px;border-radius:16px;background:#f9f2ea;border:1px solid #ead8c7;display:flex;align-items:center;justify-content:center;box-shadow:0 6px 12px rgba(47,31,22,0.12);}",
    ".dinodone-variant-card img{width:72px;height:72px;}"
  ].join("");
  Ext.util.CSS.createStyleSheet(css, "dinodone-dsm-css");
};

Ext.define("SYNO.PKG.DinoDone.Instance", {
  extend: "SYNO.SDS.AppInstance",
  appWindowName: "SYNO.PKG.DinoDone.MainWindow",
  constructor: function(config) {
    this.callParent(arguments);
  }
});

Ext.define("SYNO.PKG.DinoDone.StatusPanel", {
  extend: "Ext.Panel",
  constructor: function(config) {
    SYNO.PKG.DinoDone.applyStyles();
    this.tpl = new Ext.XTemplate(
      "<div class=\"dinodone-status\">",
      "  <div class=\"dinodone-header\">",
      "    <img src=\"/webman/3rdparty/dinodone/images/DinoDone_64.png\" alt=\"Dino Done\" />",
      "    <div>",
      "      <div class=\"dinodone-title\">Dino Done</div>",
      "      <div class=\"dinodone-subtitle\">Calm chore board</div>",
      "    </div>",
      "  </div>",
      "  <div class=\"dinodone-metrics\">",
      "    <div class=\"dinodone-metric\"><span>Pool chores</span><strong>{pool_count}</strong></div>",
      "    <div class=\"dinodone-metric\"><span>Assigned chores</span><strong>{assigned_count}</strong></div>",
      "    <div class=\"dinodone-metric\"><span>Total cards</span><strong>{total_count}</strong></div>",
      "  </div>",
      "  <div class=\"dinodone-note\">Last updated: {updated_at}</div>",
      "  <a class=\"dinodone-link\" href=\"/dinodone\" target=\"_blank\">Open Dino Done</a>",
      "</div>"
    );

    config = Ext.apply(
      {
        border: false,
        autoScroll: true,
        bodyStyle: "padding:16px;",
        cls: "dinodone-shell dinodone-toolbar",
        tbar: [
          {
            xtype: "syno_button",
            text: "Refresh",
            scope: this,
            handler: this.refreshStatus
          }
        ]
      },
      config
    );

    this.callParent([config]);
    this.on("afterrender", this.refreshStatus, this);
    this.on("activate", this.refreshStatus, this);
  },

  refreshStatus: function() {
    Ext.Ajax.request({
      url: SYNO.PKG.DinoDone.getBaseUrl() + "/api/board",
      method: "GET",
      scope: this,
      success: function(resp) {
        var data = {};
        try {
          data = Ext.decode(resp.responseText);
        } catch (err) {
          data = {};
        }
        var poolCount = (data.pool || []).length;
        var totalCount = poolCount;
        if (data.by_actor) {
          for (var key in data.by_actor) {
            if (data.by_actor.hasOwnProperty(key)) {
              totalCount += (data.by_actor[key] || []).length;
            }
          }
        }
        var assignedCount = Math.max(totalCount - poolCount, 0);
        this.update(this.tpl.apply({
          pool_count: poolCount,
          assigned_count: assignedCount,
          total_count: totalCount,
          updated_at: new Date().toLocaleString()
        }));
      },
      failure: function() {
        this.update(this.tpl.apply({
          pool_count: "-",
          assigned_count: "-",
          total_count: "-",
          updated_at: "Failed to fetch"
        }));
      }
    });
  }
});

Ext.define("SYNO.PKG.DinoDone.ChoresPanel", {
  extend: "Ext.Panel",
  constructor: function(config) {
    SYNO.PKG.DinoDone.applyStyles();
    this.choreStore = new Ext.data.JsonStore({
      fields: ["id", "name", "variants"],
      data: []
    });

    this.detailPanel = new Ext.Panel({
      region: "center",
      border: false,
      autoScroll: true,
      cls: "dinodone-chore-shell",
      bodyCls: "dinodone-chore-detail",
      html: "<div class=\"dinodone-chore-title\">Select a chore</div>"
    });

    this.listPanel = new Ext.grid.GridPanel({
      region: "west",
      width: 220,
      split: true,
      border: false,
      cls: "dinodone-chore-shell dinodone-chore-list",
      store: this.choreStore,
      sm: new Ext.grid.RowSelectionModel({
        singleSelect: true,
        listeners: {
          scope: this,
          selectionchange: this.onSelectChore
        }
      }),
      hideHeaders: true,
      columns: [{ dataIndex: "name", flex: 1 }]
    });

    config = Ext.apply(
      {
        border: false,
        layout: "border",
        bodyStyle: "padding:16px;",
        cls: "dinodone-shell dinodone-toolbar",
        tbar: [
          {
            xtype: "syno_button",
            text: "Refresh",
            scope: this,
            handler: this.refreshChores
          }
        ],
        items: [this.listPanel, this.detailPanel]
      },
      config
    );

    this.callParent([config]);
    this.on("afterrender", this.refreshChores, this);
  },

  onSelectChore: function(selectionModel) {
    var selections = selectionModel ? selectionModel.getSelections() : [];
    if (!selections || selections.length === 0) {
      this.detailPanel.update("<div class=\"dinodone-chore-title\">Select a chore</div>");
      return;
    }
    var chore = selections[0].data;
    var cards = "";
    (chore.variants || []).forEach(function(variant) {
      cards += "<div class=\"dinodone-variant-card\"><img src=\"" +
        Ext.util.Format.htmlEncode(variant.icon_path) +
        "\" alt=\"\" /></div>";
    });
    var html = "<div class=\"dinodone-chore-title\">" +
      Ext.util.Format.htmlEncode(chore.name) +
      "</div><div class=\"dinodone-variant-grid\">" +
      cards +
      "</div>";
    this.detailPanel.update(html);
  },

  refreshChores: function() {
    Ext.Ajax.request({
      url: SYNO.PKG.DinoDone.getBaseUrl() + "/api/chores",
      method: "GET",
      scope: this,
      success: function(resp) {
        var data = {};
        try {
          data = Ext.decode(resp.responseText);
        } catch (err) {
          data = {};
        }
        this.choreStore.loadData(data.chores || []);
        if ((data.chores || []).length > 0) {
          this.listPanel.getSelectionModel().select(0);
        } else {
          this.detailPanel.update("<div class=\"dinodone-chore-title\">No chores found</div>");
        }
      },
      failure: function() {
        this.detailPanel.update("<div class=\"dinodone-chore-title\">Failed to load chores</div>");
      }
    });
  }
});

Ext.define("SYNO.PKG.DinoDone.MainWindow", {
  extend: "SYNO.SDS.AppWindow",
  constructor: function(config) {
    var statusPanel = new SYNO.PKG.DinoDone.StatusPanel({ title: "Status" });
    var choresPanel = new SYNO.PKG.DinoDone.ChoresPanel({ title: "Chores" });

    config = Ext.apply(
      {
        title: "Dino Done",
        width: 720,
        height: 520,
        layout: "fit",
        cls: "dinodone-shell",
        icon: "/webman/3rdparty/dinodone/images/DinoDone_24.png",
        items: [
          {
            xtype: "tabpanel",
            border: false,
            deferredRender: false,
            items: [statusPanel, choresPanel]
          }
        ]
      },
      config
    );

    this.callParent([config]);
  }
});
