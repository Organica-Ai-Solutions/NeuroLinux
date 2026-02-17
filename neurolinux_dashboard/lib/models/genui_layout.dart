class GenUILayout {
  final String id;
  final String name;
  final String robotType;
  final String context;
  final List<GenUIComponent> components;
  final int gridColumns;
  final int gridRows;
  final String theme;
  final Map<String, dynamic> metadata;

  const GenUILayout({
    required this.id,
    required this.name,
    required this.robotType,
    required this.context,
    this.components = const [],
    this.gridColumns = 12,
    this.gridRows = 8,
    this.theme = 'dark',
    this.metadata = const {},
  });

  factory GenUILayout.fromJson(Map<String, dynamic> json) {
    return GenUILayout(
      id: json['id'] as String,
      name: json['name'] as String,
      robotType: json['robotType'] as String,
      context: json['context'] as String,
      components: (json['components'] as List<dynamic>?)
          ?.map((c) => GenUIComponent.fromJson(c as Map<String, dynamic>))
          .toList() ?? [],
      gridColumns: json['gridColumns'] as int? ?? 12,
      gridRows: json['gridRows'] as int? ?? 8,
      theme: json['theme'] as String? ?? 'dark',
      metadata: Map<String, dynamic>.from(json['metadata'] ?? {}),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'name': name,
      'robotType': robotType,
      'context': context,
      'components': components.map((c) => c.toJson()).toList(),
      'gridColumns': gridColumns,
      'gridRows': gridRows,
      'theme': theme,
      'metadata': metadata,
    };
  }
}

class GenUIComponent {
  final String id;
  final String widgetType;
  final String label;
  final Map<String, double> position;
  final Map<String, double> size;
  final Map<String, dynamic> properties;
  final Map<String, String> bindings;
  final Map<String, String> actions;
  final Map<String, dynamic> style;
  final bool visible;
  final bool enabled;

  const GenUIComponent({
    required this.id,
    required this.widgetType,
    required this.label,
    this.position = const {'x': 0, 'y': 0},
    this.size = const {'width': 1, 'height': 1},
    this.properties = const {},
    this.bindings = const {},
    this.actions = const {},
    this.style = const {},
    this.visible = true,
    this.enabled = true,
  });

  factory GenUIComponent.fromJson(Map<String, dynamic> json) {
    return GenUIComponent(
      id: json['id'] as String,
      widgetType: json['widgetType'] as String,
      label: json['label'] as String,
      position: Map<String, double>.from(
        (json['position'] as Map<String, dynamic>?)?.map(
          (k, v) => MapEntry(k, (v as num).toDouble()),
        ) ?? {'x': 0, 'y': 0},
      ),
      size: Map<String, double>.from(
        (json['size'] as Map<String, dynamic>?)?.map(
          (k, v) => MapEntry(k, (v as num).toDouble()),
        ) ?? {'width': 1, 'height': 1},
      ),
      properties: Map<String, dynamic>.from(json['properties'] ?? {}),
      bindings: Map<String, String>.from(json['bindings'] ?? {}),
      actions: Map<String, String>.from(json['actions'] ?? {}),
      style: Map<String, dynamic>.from(json['style'] ?? {}),
      visible: json['visible'] as bool? ?? true,
      enabled: json['enabled'] as bool? ?? true,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'widgetType': widgetType,
      'label': label,
      'position': position,
      'size': size,
      'properties': properties,
      'bindings': bindings,
      'actions': actions,
      'style': style,
      'visible': visible,
      'enabled': enabled,
    };
  }
}
