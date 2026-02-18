import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';

import '../theme/neurolinux_theme.dart';

class NISChatInterface extends StatefulWidget {
  final Function(String message)? onMessage;
  final List<ChatMessage> messages;
  final bool showVoiceInput;
  final String? placeholder;

  const NISChatInterface({
    super.key,
    this.onMessage,
    this.messages = const [],
    this.showVoiceInput = true,
    this.placeholder,
  });

  @override
  State<NISChatInterface> createState() => _NISChatInterfaceState();
}

class _NISChatInterfaceState extends State<NISChatInterface> {
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  final FocusNode _focusNode = FocusNode();
  bool _isListening = false;

  @override
  void dispose() {
    _controller.dispose();
    _scrollController.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  void _sendMessage() {
    final text = _controller.text.trim();
    if (text.isEmpty) return;

    widget.onMessage?.call(text);
    _controller.clear();
    _focusNode.requestFocus();

    // Scroll to bottom
    Future.delayed(const Duration(milliseconds: 100), () {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: NeuroLinuxTheme.cardDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
        ),
      ),
      child: Column(
        children: [
          // Header
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              border: Border(
                bottom: BorderSide(
                  color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
                ),
              ),
            ),
            child: Row(
              children: [
                Icon(
                  Icons.chat_bubble_outline,
                  color: NeuroLinuxTheme.primaryColor,
                  size: 20,
                ),
                const SizedBox(width: 8),
                Text(
                  'NIS Protocol Chat',
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                    color: NeuroLinuxTheme.primaryColor,
                  ),
                ),
                const Spacer(),
                Container(
                  width: 8,
                  height: 8,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: NeuroLinuxTheme.accentColor,
                  ),
                ),
                const SizedBox(width: 6),
                Text(
                  'Connected',
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: NeuroLinuxTheme.accentColor,
                  ),
                ),
              ],
            ),
          ),
          // Messages
          Expanded(
            child: widget.messages.isEmpty
                ? _buildEmptyState()
                : ListView.builder(
                    controller: _scrollController,
                    padding: const EdgeInsets.all(16),
                    itemCount: widget.messages.length,
                    itemBuilder: (context, index) {
                      return _MessageBubble(message: widget.messages[index]);
                    },
                  ),
          ),
          // Input
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              border: Border(
                top: BorderSide(
                  color: NeuroLinuxTheme.primaryColor.withOpacity(0.1),
                ),
              ),
            ),
            child: Row(
              children: [
                // Voice input button
                if (widget.showVoiceInput)
                  IconButton(
                    onPressed: () {
                      setState(() => _isListening = !_isListening);
                    },
                    icon: Icon(
                      _isListening ? Icons.mic : Icons.mic_none,
                      color: _isListening
                          ? NeuroLinuxTheme.errorColor
                          : NeuroLinuxTheme.textSecondary,
                    ),
                  ),
                // Text input
                Expanded(
                  child: TextField(
                    controller: _controller,
                    focusNode: _focusNode,
                    decoration: InputDecoration(
                      hintText: widget.placeholder ?? 'Type a command...',
                      hintStyle: TextStyle(
                        color: NeuroLinuxTheme.textMuted,
                      ),
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 12,
                      ),
                    ),
                    style: const TextStyle(color: Colors.white),
                    onSubmitted: (_) => _sendMessage(),
                  ),
                ),
                // Send button
                IconButton(
                  onPressed: _sendMessage,
                  icon: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: NeuroLinuxTheme.primaryColor,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(
                      Icons.send,
                      color: Colors.black,
                      size: 18,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.smart_toy_outlined,
            size: 48,
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.5),
          ),
          const SizedBox(height: 16),
          Text(
            'NIS Protocol Ready',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(
              color: NeuroLinuxTheme.textSecondary,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Type a command or use voice input',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
              color: NeuroLinuxTheme.textMuted,
            ),
          ),
          const SizedBox(height: 24),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            alignment: WrapAlignment.center,
            children: [
              _SuggestionChip(
                label: 'Move forward',
                onTap: () => widget.onMessage?.call('Move forward'),
              ),
              _SuggestionChip(
                label: 'Show status',
                onTap: () => widget.onMessage?.call('Show status'),
              ),
              _SuggestionChip(
                label: 'Take photo',
                onTap: () => widget.onMessage?.call('Take photo'),
              ),
              _SuggestionChip(
                label: 'Pick up red cube',
                onTap: () => widget.onMessage?.call('Pick up the red cube'),
              ),
              _SuggestionChip(
                label: 'Wave hello',
                onTap: () => widget.onMessage?.call('Wave hello'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class ChatMessage {
  final String content;
  final bool isUser;
  final DateTime timestamp;
  final String? action;

  const ChatMessage({
    required this.content,
    required this.isUser,
    required this.timestamp,
    this.action,
  });
}

class _MessageBubble extends StatelessWidget {
  final ChatMessage message;

  const _MessageBubble({required this.message});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        mainAxisAlignment:
            message.isUser ? MainAxisAlignment.end : MainAxisAlignment.start,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (!message.isUser) ...[
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: NeuroLinuxTheme.primaryColor.withOpacity(0.2),
              ),
              child: Icon(
                Icons.smart_toy,
                color: NeuroLinuxTheme.primaryColor,
                size: 18,
              ),
            ),
            const SizedBox(width: 8),
          ],
          Flexible(
            child: Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: message.isUser
                    ? NeuroLinuxTheme.primaryColor.withOpacity(0.2)
                    : NeuroLinuxTheme.surfaceDark,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: message.isUser
                      ? NeuroLinuxTheme.primaryColor.withOpacity(0.3)
                      : NeuroLinuxTheme.textMuted.withOpacity(0.2),
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  MarkdownBody(
                    data: message.content,
                    styleSheet: MarkdownStyleSheet(
                      p: TextStyle(
                        color: message.isUser
                            ? Colors.white
                            : NeuroLinuxTheme.textSecondary,
                      ),
                      code: TextStyle(
                        backgroundColor: Colors.black26,
                        color: NeuroLinuxTheme.primaryColor,
                      ),
                    ),
                  ),
                  if (message.action != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: NeuroLinuxTheme.accentColor.withOpacity(0.2),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.play_arrow,
                              size: 14,
                              color: NeuroLinuxTheme.accentColor,
                            ),
                            const SizedBox(width: 4),
                            Text(
                              message.action!,
                              style: TextStyle(
                                color: NeuroLinuxTheme.accentColor,
                                fontSize: 12,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
          if (message.isUser) ...[
            const SizedBox(width: 8),
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: NeuroLinuxTheme.secondaryColor.withOpacity(0.2),
              ),
              child: Icon(
                Icons.person,
                color: NeuroLinuxTheme.secondaryColor,
                size: 18,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _SuggestionChip extends StatelessWidget {
  final String label;
  final VoidCallback onTap;

  const _SuggestionChip({
    required this.label,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(20),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        decoration: BoxDecoration(
          color: NeuroLinuxTheme.surfaceDark,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: NeuroLinuxTheme.primaryColor.withOpacity(0.3),
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            color: NeuroLinuxTheme.primaryColor,
            fontSize: 12,
          ),
        ),
      ),
    );
  }
}
