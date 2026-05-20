/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import { t } from '@apache-superset/core/translation';
import { css, styled } from '@apache-superset/core/theme';
import MessageInput from './MessageInput';
import MessageList from './MessageList';
import SchemaSummary from './SchemaSummary';
import useAiChat from './hooks/useAiChat';
import type { AiSqlLabContext } from './hooks/useSqlLabContext';

const PanelBody = styled.div`
  ${({ theme }) => css`
    display: flex;
    flex: 1;
    width: 100%;
    min-height: 0;
    box-sizing: border-box;
    flex-direction: column;
    align-items: stretch;
    gap: ${theme.sizeUnit * 3}px;
    padding: ${theme.sizeUnit * 3}px;
  `}
`;

const ScrollArea = styled.div`
  flex: 1;
  width: 100%;
  min-height: 0;
  overflow: auto;
`;

const ErrorMessage = styled.div`
  color: ${({ theme }) => theme.colorErrorText};
`;

const Notice = styled.div`
  color: ${({ theme }) => theme.colorTextSecondary};
`;

const Hint = styled.div`
  color: ${({ theme }) => theme.colorTextSecondary};
  font-size: ${({ theme }) => theme.fontSizeSM}px;
`;

type ChatPanelProps = {
  context: AiSqlLabContext;
  onCopySql: (sql: string) => void;
  onInsertSql: (sql: string) => void;
};

export default function ChatPanel({
  context,
  onCopySql,
  onInsertSql,
}: ChatPanelProps) {
  const {
    abort,
    error,
    loading,
    messages,
    retryMessage,
    sendMessage,
    validateSql,
    validationMessage,
  } = useAiChat(context);

  return (
    <PanelBody>
      <SchemaSummary databaseId={context.databaseId} schema={context.schema} />
      {error && <ErrorMessage>{error}</ErrorMessage>}
      {validationMessage && <Notice>{validationMessage}</Notice>}
      <ScrollArea>
        <MessageList
          messages={messages}
          onCopySql={onCopySql}
          onInsertSql={onInsertSql}
          onRetry={retryMessage}
          onValidateSql={validateSql}
        />
      </ScrollArea>
      <MessageInput
        disabled={!context.databaseId}
        loading={loading}
        onCancel={abort}
        onSend={sendMessage}
      />
      {!context.databaseId && (
        <Hint>{t('Select a database to enable Upesi AI.')}</Hint>
      )}
    </PanelBody>
  );
}
